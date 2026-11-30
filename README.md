# Vehicle Parking Management System (ParkEase)

A clean, responsive, and complete **Vehicle Parking Management System** built as a college mini project using **HTML, CSS, JavaScript**, **Python (Django)**, and **MySQL**.

## Features

1. **Admin Login & Logout** — Secure session-based authentication (`admin` / `admin123` default).
2. **Admin Dashboard** — Real-time overview of Total, Available, and Occupied parking slots, today's & total revenue, and currently parked vehicles.
3. **Color-Coded Parking Slots** — **10 Bike Slots (`B-01` to `B-10`)** and **10 Car Slots (`C-01` to `C-10`)**, displayed in **Green** when available and **Red** when occupied.
4. **Vehicle Entry Form** — Captures Owner Name, Vehicle Number, Phone Number, and Vehicle Type (`Bike` or `Car`) with validation and duplicate-entry protection.
5. **Automatic Slot Allocation** — Automatically assigns the lowest-numbered available slot matching the vehicle type using atomic database locking.
6. **Vehicle Exit & Fee Calculation** — Calculates parking duration and fee automatically:
   - **Bike**: Rs. 10 per hour
   - **Car**: Rs. 20 per hour
   - **Minimum 1-hour charge** (rounded up to the nearest hour)
   - Generates a printable parking receipt and frees the slot immediately.
7. **Parking Slot Management** — Filter slots by Bike/Car/Available/Occupied, add new slots, delete unused slots, and exit vehicles directly from occupied slots.
8. **Vehicle Search** — Search vehicles by Vehicle Number (full or partial match) across active and past records.
9. **Vehicle Parking History** — Complete filterable history table (by vehicle type, status, entry date, or keyword) with pagination and CSV export.

## Technology Stack

- **Frontend**: HTML5, CSS3 (Blue & White responsive theme), Vanilla JavaScript
- **Backend**: Python 3, Django Framework
- **Database**: MySQL (`mysql-connector-python`)

## Project Structure

```text
mohnish project/
├── database/
│   └── schema.sql
├── parking/
│   ├── management/commands/seed_parking.py
│   ├── migrations/
│   │   ├── 0001_initial.py
│   │   └── 0002_seed_initial_data.py
│   ├── admin.py
│   ├── forms.py
│   ├── models.py
│   ├── tests.py
│   ├── urls.py
│   └── views.py
├── parking_system/
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
├── static/
│   ├── css/style.css
│   └── js/app.js
├── templates/
│   ├── base.html
│   └── parking/
│       ├── dashboard.html
│       ├── login.html
│       ├── parking_history.html
│       ├── receipt.html
│       ├── slot_management.html
│       ├── vehicle_entry.html
│       ├── vehicle_exit_confirm.html
│       ├── vehicle_exit_list.html
│       └── vehicle_search.html
├── manage.py
└── requirements.txt
```

## Setup & Running with MySQL

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Create the MySQL Database
Run the SQL script in MySQL CLI or MySQL Workbench:
```bash
mysql -u root -p < database/schema.sql
```
Or run manually in MySQL:
```sql
CREATE DATABASE IF NOT EXISTS project_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

### 3. Configure MySQL Credentials
By default, `parking_system/settings.py` connects using:
- `DB_NAME`: `project_db`
- `DB_USER`: `root`
- `DB_PASSWORD`: `"root"`
- `DB_HOST`: `localhost`
- `DB_PORT`: `3306`

Set environment variables in PowerShell before running Django commands if your MySQL password is not empty:
```powershell
$env:DB_USER="root"
$env:DB_PASSWORD="your_mysql_password"
```
*(Or update the defaults directly in `parking_system/settings.py`.)*

### 4. Run Migrations (Creates Tables & Seeds 20 Slots + Admin)
```bash
python manage.py migrate
```
This automatically creates all MySQL tables, seeds **10 Bike Slots (`B-01`..`B-10`)**, **10 Car Slots (`C-01`..`C-10`)**, and creates the default admin account:
- **Username**: `admin`
- **Password**: `admin123`

### 5. Start the Server
```bash
python manage.py runserver
```
Open `http://127.0.0.1:8000/` in your browser.
