# StockSphere – Smart Inventory Management System

**StockSphere** is a full-stack, web-based inventory management application developed to simplify and organize inventory operations for shops, warehouses, and small businesses. It replaces manual registers and disconnected spreadsheets with a centralized digital platform built using **Python (Flask)**, **PostgreSQL**, and **Bootstrap**.

> 📄 **Project Documentation:** [View Full Project Report (PDF)](StockSphere_Project_Report.pdf)

---

## ✨ Features & Modules

- **Login & Authentication:** Session-based user login and logout that restricts dashboard access to authorized users.
- **Inventory Dashboard:** Real-time summary cards for **Total Products**, **Units in Stock**, **Low Stock Items**, and **Stock Cost Value (`₹`)**, along with an automated low-stock alert banner and quick-action buttons (`Add Product`, `Stock IN`, `Stock OUT`, `Refresh Data`).
- **Product Inventory Management:** Manage product records including SKU, category, supplier, cost price, selling price, quantity, and reorder level, with search by name/SKU, multi-criteria filtering, sorting, input validation, and pagination.
- **Supplier Management:** Centralized directory to add, edit, and delete supplier records (supplier name, contact person, email, phone, and address) with pagination.
- **Stock Transactions:** Record **Stock IN** and **Stock OUT** movements with quantity validation and references, plus view recent stock activity history.
- **Reports & Analytics:** View Total Stock IN, Total Stock OUT, and Net Stock Movement over custom date ranges, track Inventory by Category and Low-Stock Products, and export reports to **CSV**.

---

## 🛠️ Tech Stack & Architecture

- **Frontend:** HTML5, CSS3, JavaScript, Bootstrap
- **Backend:** Python, Flask
- **Database:** PostgreSQL (administered via pgAdmin 4)
- **Development Tools:** Visual Studio Code, Git & GitHub

### System Flow
```text
User (Browser) → Frontend (HTML/CSS/JS/Bootstrap) → Backend (Python - Flask) → Database (PostgreSQL)
