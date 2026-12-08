
import os
from datetime import datetime, timezone

from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from dotenv import load_dotenv
from sqlalchemy import URL, text, CheckConstraint

load_dotenv()

app = Flask(__name__)

app.secret_key = os.getenv("FLASK_SECRET_KEY")
def login_required():
    if not session.get("user_id"):
        return jsonify({
            "success": False,
            "message": "Please log in to access this resource."
        }), 401

    return None
def admin_required():
    if not session.get("user_id"):
        return jsonify({
            "success": False,
            "message": "Please log in to access this resource."
        }), 401

    if session.get("role") != "admin":
        return jsonify({
            "success": False,
            "message": "Administrator access required."
        }), 403

    return None

database_url = URL.create(
    drivername="postgresql+psycopg",
    username=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    host=os.getenv("DB_HOST", "localhost"),
    port=int(os.getenv("DB_PORT", "5432")),
    database=os.getenv("DB_NAME", "stocksphere_db"),
)

app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)


class User(db.Model):
    __tablename__ = "users"

    user_id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="admin")
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )


class Supplier(db.Model):
    __tablename__ = "suppliers"

    supplier_id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    contact_person = db.Column(db.String(100))
    email = db.Column(db.String(120))
    phone = db.Column(db.String(30))
    address = db.Column(db.Text)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )


class Product(db.Model):
    __tablename__ = "products"

    product_id = db.Column(db.Integer, primary_key=True)
    sku = db.Column(db.String(50), unique=True, nullable=False)
    name = db.Column(db.String(150), nullable=False)
    category = db.Column(db.String(80))
    description = db.Column(db.Text)
    supplier_id = db.Column(
        db.Integer,
        db.ForeignKey("suppliers.supplier_id"),
        nullable=True,
    )
    supplier = db.relationship("Supplier", backref="products")
    cost_price = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    selling_price = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    quantity = db.Column(db.Integer, nullable=False, default=0)
    reorder_level = db.Column(db.Integer, nullable=False, default=10)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        CheckConstraint("cost_price >= 0", name="ck_product_cost_price"),
        CheckConstraint("selling_price >= 0", name="ck_product_selling_price"),
        CheckConstraint("quantity >= 0", name="ck_product_quantity"),
        CheckConstraint("reorder_level >= 0", name="ck_product_reorder_level"),
    )


class StockTransaction(db.Model):
    __tablename__ = "stock_transactions"

    transaction_id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(
        db.Integer,
        db.ForeignKey("products.product_id"),
        nullable=False,
    )
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.user_id"),
        nullable=True,
    )
    transaction_type = db.Column(db.String(10), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    unit_price = db.Column(db.Numeric(12, 2))
    reference = db.Column(db.String(100))
    notes = db.Column(db.Text)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        CheckConstraint(
            "transaction_type IN ('IN', 'OUT')",
            name="ck_transaction_type",
        ),
        CheckConstraint("quantity > 0", name="ck_transaction_quantity"),
    )



from flask import render_template

@app.route("/")
def home():
    return render_template("index.html")


@app.route("/db-check")
def db_check():
    try:
        with db.engine.connect() as connection:
            database_name = connection.execute(
                text("SELECT current_database()")
            ).scalar_one()

        return {
            "status": "success",
            "database": database_name,
        }
    except Exception:
        app.logger.exception("Database check failed")
        return {"status": "error"}, 500


@app.route("/setup-db", methods=["POST"])
def setup_db():
    try:
        with app.app_context():
            db.create_all()

        return {
            "status": "success",
            "message": "Core inventory tables created successfully.",
            "tables": [
                "users",
                "suppliers",
                "products",
                "stock_transactions",
            ],
        }
    except Exception:
        app.logger.exception("Database setup failed")
        return {"status": "error"}, 500

from flask import Flask, request, jsonify, render_template, session, redirect, url_for
from werkzeug.security import generate_password_hash, check_password_hash

@app.route("/api/suppliers", methods=["GET"])
def get_suppliers():
    auth_error = login_required()
    if auth_error:
        return auth_error
    try:
        suppliers = Supplier.query.order_by(Supplier.supplier_id.desc()).all()

        return jsonify([
            {
                "supplier_id": supplier.supplier_id,
                "name": supplier.name,
                "contact_person": supplier.contact_person,
                "email": supplier.email,
                "phone": supplier.phone,
                "address": supplier.address,
                "created_at": (
                    supplier.created_at.isoformat()
                    if supplier.created_at else None
                )
            }
            for supplier in suppliers
        ]), 200

    except Exception as e:
        app.logger.exception("Failed to retrieve suppliers")
        return jsonify({
            "success": False,
            "message": "Failed to retrieve suppliers."
        }), 500

@app.route("/api/suppliers", methods=["POST"])
def create_supplier():
    auth_error = admin_required()
    if auth_error:
        return auth_error
    data = request.get_json(silent=True)

    if not data:
        return jsonify({
            "success": False,
            "message": "Request body must contain valid JSON."
        }), 400

    name = str(data.get("name") or "").strip()

    if not name:
        return jsonify({
            "success": False,
            "message": "Supplier name is required."
        }), 400

    supplier = Supplier(
        name=name,
        contact_person=data.get("contact_person"),
        email=data.get("email"),
        phone=data.get("phone"),
        address=data.get("address")
    )

    try:
        db.session.add(supplier)
        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Supplier created successfully.",
            "supplier_id": supplier.supplier_id
        }), 201

    except Exception:
        db.session.rollback()
        app.logger.exception("Failed to create supplier")
        return jsonify({
            "success": False,
            "message": "Failed to create supplier."
        }), 500
@app.route("/api/suppliers/<int:supplier_id>", methods=["PUT"])
def update_supplier(supplier_id):
    auth_error = admin_required()
    if auth_error:
        return auth_error
    supplier = db.session.get(Supplier, supplier_id)

    if supplier is None:
        return jsonify({
            "success": False,
            "message": "Supplier not found."
        }), 404

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "message": "Request body must contain a JSON object."
        }), 400

    if "name" in data:
        name = str(data.get("name") or "").strip()

        if not name:
            return jsonify({
                "success": False,
                "message": "Supplier name is required."
            }), 400

        supplier.name = name

    for field in ("contact_person", "email", "phone", "address"):
        if field in data:
            value = data[field]
            setattr(supplier, field, value.strip() if isinstance(value, str) else value)

    try:
        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Supplier updated successfully.",
            "supplier_id": supplier.supplier_id
        }), 200

    except Exception:
        db.session.rollback()
        app.logger.exception("Failed to update supplier")

        return jsonify({
            "success": False,
            "message": "Failed to update supplier."
        }), 500
@app.route("/api/suppliers/<int:supplier_id>", methods=["DELETE"])
def delete_supplier(supplier_id):
    auth_error = admin_required()
    if auth_error:
        return auth_error
    supplier = db.session.get(Supplier, supplier_id)

    if supplier is None:
        return jsonify({
            "success": False,
            "message": "Supplier not found."
        }), 404

    # Prevent deletion if products are linked to this supplier
    linked_products = Product.query.filter_by(
        supplier_id=supplier_id
    ).first()

    if linked_products:
        return jsonify({
            "success": False,
            "message": "Cannot delete supplier because products are linked to it."
        }), 409

    try:
        db.session.delete(supplier)
        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Supplier deleted successfully.",
            "supplier_id": supplier_id
        }), 200

    except Exception:
        db.session.rollback()
        app.logger.exception("Failed to delete supplier")

        return jsonify({
            "success": False,
            "message": "Failed to delete supplier."
        }), 500
@app.route("/api/products", methods=["GET"])
def get_products():
        auth_error = login_required()
        if auth_error:
            return auth_error
        
        products = Product.query.order_by(
            Product.product_id.desc()
        ).all()

        return jsonify([
        {
            "product_id": p.product_id,
            "sku": p.sku,
            "name": p.name,
            "category": p.category,
            "cost_price": float(p.cost_price),
            "selling_price": float(p.selling_price),
            "quantity": p.quantity,
            "reorder_level": p.reorder_level,
            "supplier_id": p.supplier_id,
            "supplier_name": (
                p.supplier.name if p.supplier else None
            )
        }
        for p in products
    ])

@app.route("/api/products", methods=["POST"])
def add_product():
    auth_error = login_required()
    if auth_error:            
        return auth_error
    data = request.get_json(silent=True)

    if not data:
        return jsonify({"error": "Please provide product data as JSON."}), 400

    required_fields = ["sku", "name", "cost_price", "selling_price"]

    missing_fields = [
        field for field in required_fields
        if field not in data or data[field] in (None, "")
    ]

    if missing_fields:
        return jsonify({
            "error": "Missing required fields.",
            "fields": missing_fields
        }), 400

    try:
        cost_price = float(data["cost_price"])
        selling_price = float(data["selling_price"])
        quantity = int(data.get("quantity", 0))
        reorder_level = int(data.get("reorder_level", 10))

        if cost_price < 0 or selling_price < 0:
            return jsonify({"error": "Prices cannot be negative."}), 400

        if quantity < 0 or reorder_level < 0:
            return jsonify({
                "error": "Quantity and reorder level cannot be negative."
            }), 400

        supplier_id = data.get("supplier_id")
        if supplier_id not in (None, ""):
            supplier_id = int(supplier_id)
            if db.session.get(Supplier, supplier_id) is None:
                return jsonify({"error": "Supplier not found."}), 400
        else:
            supplier_id = None

        product = Product(
            sku=str(data["sku"]).strip(),
            name=str(data["name"]).strip(),
            category=data.get("category"),
            description=data.get("description"),
            supplier_id=supplier_id,
            cost_price=cost_price,
            selling_price=selling_price,
            quantity=quantity,
            reorder_level=reorder_level
        )

        if not product.sku or not product.name:
            return jsonify({"error": "SKU and name cannot be blank."}), 400

        db.session.add(product)
        db.session.commit()

        return jsonify({
            "message": "Product added successfully.",
            "product_id": product.product_id,
            "sku": product.sku,
            "name": product.name
        }), 201

    except (ValueError, TypeError):
        db.session.rollback()
        return jsonify({
            "error": "Check that prices, quantity, and supplier ID are valid numbers."
        }), 400

    except Exception:
        db.session.rollback()
        app.logger.exception("Failed to add product")
        return jsonify({
            "error": "Could not add product. Check that the SKU is unique and the data is valid."
        }), 400


@app.route("/api/products/<int:product_id>", methods=["PUT"])
def update_product(product_id):
    auth_error = login_required()
    if auth_error:
        return auth_error
    product = db.session.get(Product, product_id)

    if product is None:
        return jsonify({
            "success": False,
            "message": "Product not found"
        }), 404

    data = request.get_json(silent=True)

    if not data:
        return jsonify({
            "success": False,
            "message": "Request body must contain JSON data"
        }), 400

    try:
        if "sku" in data:
            product.sku = data["sku"].strip()

        if "name" in data:
            product.name = data["name"].strip()

        if "category" in data:
            product.category = data["category"].strip()

        if "quantity" in data:
            product.quantity = int(data["quantity"])

        if "cost_price" in data:
            product.cost_price = float(data["cost_price"])

        if "selling_price" in data:
            product.selling_price = float(data["selling_price"])

        if "reorder_level" in data:
            product.reorder_level = int(data["reorder_level"])

        if "description" in data:
            product.description = data["description"]

        if "supplier_id" in data:
            supplier_id = data["supplier_id"]

            if supplier_id in (None, ""):
                product.supplier_id = None
            else:
                supplier_id = int(supplier_id)

                if db.session.get(Supplier, supplier_id) is None:
                    return jsonify({
                        "success": False,
                        "message": "Supplier not found"
                    }), 400

                product.supplier_id = supplier_id

        if (
            not product.sku
            or not product.name
            or product.quantity < 0
            or product.cost_price < 0
            or product.selling_price < 0
            or product.reorder_level < 0
        ):
            return jsonify({
                "success": False,
                "message": "Invalid product details"
            }), 400

        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Product updated successfully",
            "product": {
    "product_id": product.product_id,
    "sku": product.sku,
                "name": product.name,
                "category": product.category,
                "quantity": product.quantity,
                "cost_price": product.cost_price,
                "selling_price": product.selling_price,
                "reorder_level": product.reorder_level,
                "description": product.description
            }
        }), 200

    except (ValueError, TypeError):
        db.session.rollback()
        return jsonify({
            "success": False,
            "message": "Invalid number format"
        }), 400

    except Exception:
        db.session.rollback()
        return jsonify({
            "success": False,
            "message": "Could not update product. Check the server logs."
        }), 500

    
@app.route("/api/products/<int:product_id>", methods=["DELETE"])
def delete_product(product_id):
    auth_error = admin_required()
    if auth_error:
        return auth_error
    product = db.session.get(Product, product_id)

    if product is None:
        return jsonify({
            "success": False,
            "message": "Product not found"
        }), 404

    try:
        db.session.delete(product)
        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Product deleted successfully",
            "product_id": product_id
        }), 200

    except Exception:
        db.session.rollback()
        app.logger.exception("Failed to delete product")

        return jsonify({
            "success": False,
            "message": "Could not delete product"
        }), 500


@app.route("/api/dashboard/stats", methods=["GET"])
def dashboard_stats():
    auth_error = login_required()
    if auth_error:
        return auth_error
    try:
        total_products = Product.query.count()

        total_stock_units = (
            db.session.query(
                db.func.coalesce(db.func.sum(Product.quantity), 0)
            ).scalar()
        )

        low_stock_products = Product.query.filter(
            Product.quantity <= Product.reorder_level
        ).count()

        inventory_value = (
            db.session.query(
                db.func.coalesce(
                    db.func.sum(Product.quantity * Product.cost_price), 0
                )
            ).scalar()
        )

        return jsonify({
            "success": True,
            "total_products": total_products,
            "total_stock_units": int(total_stock_units),
            "low_stock_products": low_stock_products,
            "inventory_value": float(inventory_value)
        }), 200

    except Exception:
        db.session.rollback()
        app.logger.exception("Failed to calculate dashboard statistics")
        return jsonify({
            "success": False,
            "message": "Could not load dashboard statistics"
        }), 500

@app.route("/api/stock-transactions", methods=["POST"])
def create_stock_transaction():
    auth_error = login_required()
    if auth_error:
        return auth_error
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "message": "Request body must contain JSON data"
        }), 400

    try:
        product_id = int(data.get("product_id"))
        quantity = int(data.get("quantity"))
        transaction_type = str(
            data.get("transaction_type", "")
        ).strip().upper()

        if product_id <= 0 or quantity <= 0:
            return jsonify({
                "success": False,
                "message": "Product ID and quantity must be positive"
            }), 400

        if transaction_type not in ("IN", "OUT"):
            return jsonify({
                "success": False,
                "message": "transaction_type must be IN or OUT"
            }), 400

        product = db.session.get(Product, product_id)

        if product is None:
            return jsonify({
                "success": False,
                "message": "Product not found"
            }), 404

        if transaction_type == "OUT" and quantity > product.quantity:
            return jsonify({
                "success": False,
                "message": "Insufficient stock for this transaction",
                "available_quantity": product.quantity
            }), 400

        if transaction_type == "IN":
            product.quantity += quantity
        else:
            product.quantity -= quantity

        unit_price = data.get("unit_price")

        if unit_price is not None:
            unit_price = float(unit_price)

            if unit_price < 0:
                raise ValueError("Unit price cannot be negative")

        transaction = StockTransaction(
            product_id=product_id,
            transaction_type=transaction_type,
            quantity=quantity,
            unit_price=unit_price,
            reference=data.get("reference"),
            notes=data.get("notes")
        )

        db.session.add(transaction)
        db.session.commit()


        return jsonify({
            "success": True,
            "message": "Stock transaction recorded successfully",
            "transaction": {
                "transaction_id": transaction.transaction_id,
                "product_id": product.product_id,
                "product_name": product.name,
                "transaction_type": transaction.transaction_type,
                "quantity": transaction.quantity,
                "remaining_stock": product.quantity,
                "unit_price": (
                    float(transaction.unit_price)
                    if transaction.unit_price is not None
                    else None
                ),
                "reference": transaction.reference,
                "notes": transaction.notes,
                "created_at": transaction.created_at.isoformat()
            }
        }), 201

    except (ValueError, TypeError):
        db.session.rollback()
        return jsonify({
            "success": False,
            "message": "Invalid input values"
        }), 400

    except Exception:
        db.session.rollback()
        app.logger.exception("Failed to record stock transaction")
        return jsonify({
            "success": False,
            "message": "Could not record stock transaction"
        }), 500


@app.route("/api/stock-transactions", methods=["GET"])
def get_stock_transactions():
    auth_error = login_required()
    if auth_error:
        return auth_error
    try:
        transactions = (
            StockTransaction.query
            .join(Product, StockTransaction.product_id == Product.product_id)
            .order_by(StockTransaction.created_at.desc())
            .all()
        )

        result = []

        for transaction in transactions:
            product = db.session.get(Product, transaction.product_id)

            result.append({
                "transaction_id": transaction.transaction_id,
                "product_id": transaction.product_id,
                "product_name": product.name if product else None,
                "sku": product.sku if product else None,
                "transaction_type": transaction.transaction_type,
                "quantity": transaction.quantity,
                "unit_price": (
                    float(transaction.unit_price)
                    if transaction.unit_price is not None
                    else None
                ),
                "reference": transaction.reference,
                "notes": transaction.notes,
                "created_at": transaction.created_at.isoformat()
            })

        return jsonify({
            "success": True,
            "count": len(result),
            "transactions": result
        }), 200

    except Exception:
        app.logger.exception("Failed to fetch stock transactions")
        return jsonify({
            "success": False,
            "message": "Could not retrieve stock transactions"
        }), 500


@app.route("/api/reports/inventory-by-category", methods=["GET"])
def inventory_by_category():
    auth_error = login_required()
    if auth_error:
        return auth_error
    try:
        results = (
            db.session.query(
                Product.category,
                db.func.count(Product.product_id).label("product_count"),
                db.func.coalesce(
                    db.func.sum(Product.quantity), 0
                ).label("total_units"),
                db.func.coalesce(
                    db.func.sum(Product.quantity * Product.cost_price), 0
                ).label("inventory_value")
            )
            .group_by(Product.category)
            .order_by(Product.category)
            .all()
        )

        report = [
            {
                "category": category or "Uncategorized",
                "product_count": int(product_count),
                "total_units": int(total_units),
                "inventory_value": float(inventory_value)
            }
            for category, product_count, total_units, inventory_value in results
        ]

        return jsonify({
            "success": True,
            "count": len(report),
            "report": report
        }), 200

    except Exception:
        db.session.rollback()
        app.logger.exception("Failed to generate inventory category report")
        return jsonify({
            "success": False,
            "message": "Could not generate inventory category report"
        }), 500


@app.route("/api/reports/stock-movements", methods=["GET"])
def stock_movements_report():
    from datetime import datetime, time, timedelta
    from flask import request

    auth_error = login_required()
    if auth_error:
        return auth_error

    try:
        query_in = StockTransaction.query.filter(
            StockTransaction.transaction_type == "IN"
        )

        query_out = StockTransaction.query.filter(
            StockTransaction.transaction_type == "OUT"
        )

        start_date = request.args.get("start_date")
        end_date = request.args.get("end_date")

        if start_date:
            try:
                start = datetime.strptime(start_date, "%Y-%m-%d").date()
            except ValueError:
                return jsonify({
                    "success": False,
                    "message": "Invalid start_date. Use YYYY-MM-DD."
                }), 400

            query_in = query_in.filter(
                StockTransaction.created_at >= datetime.combine(start, time.min)
            )
            query_out = query_out.filter(
                StockTransaction.created_at >= datetime.combine(start, time.min)
            )

        if end_date:
            try:
                end = datetime.strptime(end_date, "%Y-%m-%d").date()
            except ValueError:
                return jsonify({
                    "success": False,
                    "message": "Invalid end_date. Use YYYY-MM-DD."
                }), 400

            # Include the entire end date.
            end_exclusive = datetime.combine(
                end + timedelta(days=1), time.min
            )

            query_in = query_in.filter(
                StockTransaction.created_at < end_exclusive
            )
            query_out = query_out.filter(
                StockTransaction.created_at < end_exclusive
            )

        if start_date and end_date and start > end:
            return jsonify({
                "success": False,
                "message": "start_date cannot be after end_date."
            }), 400

        stock_in = (
            db.session.query(
                db.func.coalesce(db.func.sum(StockTransaction.quantity), 0)
            )
            .filter(StockTransaction.transaction_type == "IN")
        )

        stock_out = (
            db.session.query(
                db.func.coalesce(db.func.sum(StockTransaction.quantity), 0)
            )
            .filter(StockTransaction.transaction_type == "OUT")
        )

        # Calculate totals using the date-filtered transactions.
        total_in = query_in.with_entities(
            db.func.coalesce(db.func.sum(StockTransaction.quantity), 0)
        ).scalar()

        total_out = query_out.with_entities(
            db.func.coalesce(db.func.sum(StockTransaction.quantity), 0)
        ).scalar()

        return jsonify({
            "success": True,
            "start_date": start_date,
            "end_date": end_date,
            "total_stock_in": int(total_in),
            "total_stock_out": int(total_out),
            "net_stock_movement": int(total_in) - int(total_out)
        }), 200

    except Exception:
        db.session.rollback()
        app.logger.exception("Failed to generate stock movement report")
        return jsonify({
            "success": False,
            "message": "Could not generate stock movement report"
        }), 500

@app.route("/api/reports/low-stock", methods=["GET"])
def low_stock_report():
    auth_error = login_required()
    if auth_error:
        return auth_error
    try:
        products = (
            Product.query
            .filter(Product.quantity <= Product.reorder_level)
            .order_by(Product.quantity.asc())
            .all()
        )

        report = [
            {
                "product_id": product.product_id,
                "sku": product.sku,
                "name": product.name,
                "category": product.category or "Uncategorized",
                "quantity": product.quantity,
                "reorder_level": product.reorder_level,
                "shortage": max(
                    product.reorder_level - product.quantity, 0
                )
            }
            for product in products
        ]

        return jsonify({
            "success": True,
            "count": len(report),
            "report": report
        }), 200

    except Exception:
        db.session.rollback()
        app.logger.exception("Failed to generate low-stock report")
        return jsonify({
            "success": False,
            "message": "Could not generate low-stock report"
        }), 500

@app.route("/api/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}

    username = data.get("username", "").strip()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not username or not email or not password:
        return jsonify({
            "success": False,
            "message": "Username, email, and password are required."
        }), 400

    if len(password) < 8:
        return jsonify({
            "success": False,
            "message": "Password must be at least 8 characters long."
        }), 400

    if User.query.filter_by(username=username).first():
        return jsonify({
            "success": False,
            "message": "Username already exists."
        }), 409

    if User.query.filter_by(email=email).first():
        return jsonify({
            "success": False,
            "message": "Email already exists."
        }), 409

    user = User(
        username=username,
        email=email,
        password_hash=generate_password_hash(password),
        role="staff"
    )

    try:
        db.session.add(user)
        db.session.commit()
    except Exception:
        db.session.rollback()
        app.logger.exception("Registration failed")
        return jsonify({
            "success": False,
            "message": "Registration failed. Please try again."
        }), 500

    return jsonify({
        "success": True,
        "message": "Registration successful.",
        "user": {
            "user_id": user.user_id,
            "username": user.username,
            "email": user.email,
            "role": user.role
        }
    }), 201

@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}

    username = data.get("username", "").strip()
    password = data.get("password", "")

    if not username or not password:
        return jsonify({
            "success": False,
            "message": "Username and password are required."
        }), 400

    user = User.query.filter_by(username=username).first()

    if user is None or not check_password_hash(user.password_hash, password):
        return jsonify({
            "success": False,
            "message": "Invalid username or password."
        }), 401

    session.clear()
    session["user_id"] = user.user_id
    session["username"] = user.username
    session["role"] = user.role

    return jsonify({
        "success": True,
        "message": "Login successful.",
        "user": {
            "user_id": user.user_id,
            "username": user.username,
            "email": user.email,
            "role": user.role
        }
    }), 200

@app.route("/api/me", methods=["GET"])
def current_user():
    user_id = session.get("user_id")

    if not user_id:
        return jsonify({
            "success": False,
            "message": "Not logged in."
        }), 401

    user = db.session.get(User, user_id)

    if user is None:
        session.clear()
        return jsonify({
            "success": False,
            "message": "User not found."
        }), 401

    return jsonify({
        "success": True,
        "user": {
            "user_id": user.user_id,
            "username": user.username,
            "email": user.email,
            "role": user.role
        }
    }), 200
@app.route("/api/logout", methods=["POST"])
def logout():
    session.clear()

    return jsonify({
        "success": True,
        "message": "Logout successful."
    }), 200

if __name__ == "__main__":
    app.run(debug=True)

