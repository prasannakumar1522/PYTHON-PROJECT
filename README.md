# Northline Vehicle Service Center

A local Flask web application for managing customers, vehicles, service appointments, job cards, mechanics, spare parts, invoices and workshop reports. The responsive dashboard communicates with a JSON REST API; records are stored in separate JSON files and survive application restarts.

## Run in VS Code

Open the `Vehicle_Service_Center` folder in VS Code, then open a terminal in that folder and run:

```powershell
python -m pip install -r requirements.txt
python app.py
```

If the `python` command is not available, use the Python interpreter selected in VS Code, or try `py -m pip install -r requirements.txt` followed by `py app.py`. Open `http://127.0.0.1:5000` in Google Chrome. Stop the local server with `Ctrl+C`.

The original command-line interface remains available with `python main.py`.

## Features

- Live dashboard metrics, revenue chart, workshop status, recent service activity and frequently used parts.
- Searchable customer, vehicle, appointment, job, mechanic, inventory and invoice views.
- Add, edit and delete supported records; service-history records are protected from destructive deletion.
- Customer and vehicle validation, unique registrations and mechanic assignment.
- Job completion requires a mechanic; stock usage checks availability and cannot make stock negative.
- Invoices are available only for completed jobs, calculate labour and parts totals, and open a print-ready invoice.
- Reports use saved invoices, jobs, parts and customer records.
- Appointment records are saved in `data/appointments.json` and linked to job cards by ID.

## API

The Flask API is rooted at `/api` and accepts/returns JSON. It includes `/dashboard`, `/customers`, `/vehicles`, `/appointments`, `/jobs`, `/mechanics`, `/parts`, `/invoices` and `/reports`. Collection GET routes support the `?q=` search query. Update/delete operations use a record ID path; job parts and part restocking have dedicated action routes.

## Data and Python concepts

JSON records are kept in `data/`: `customers.json`, `vehicles.json`, `appointments.json`, `jobs.json`, `mechanics.json`, `spare_parts.json` and `invoices.json`. `ServiceCenter` is the domain owner and persistence layer; the Customer, Vehicle, ServiceJob, SparePart and Invoice classes represent records. The project demonstrates classes, constructors, instance methods, encapsulated validation, collections, loops, conditions, type conversion, exceptions and file handling.

The supplied records are fictional demo data. The Flask server writes changes immediately, so the JSON files contain the live application data after use.

## Tests

Run all domain and web API tests from this folder:

```powershell
python -m unittest discover -s tests -v
```

Coverage includes customer and vehicle validation, search and updates, appointment persistence, mechanic assignment, job completion, stock checks, invoice eligibility, dashboard/report routes and JSON persistence after restart."# PYTHON-PROJECT" 
