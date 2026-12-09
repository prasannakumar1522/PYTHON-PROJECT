from reports import Reports
from service_center import ServiceCenter


def ask(prompt):
    return input(prompt).strip()


def show(items):
    if not items:
        print("No records found.")
        return
    for item in items:
        print(item.to_dict())


def run_menu(center):
    reports = Reports(center)
    while True:
        print("\nVEHICLE SERVICE CENTER MANAGEMENT SYSTEM")
        print("1. Register customer   2. Add vehicle   3. Book appointment")
        print("4. Manage job card     5. Mechanics     6. Spare parts")
        print("7. Invoices            8. Reports       9. Search records")
        print("10. View all records   11. Exit")
        choice = ask("Select an option: ")
        try:
            if choice == "1":
                record = center.add_customer(ask("Customer name: "), ask("Phone: "))
                print(f"Registered customer {record.customer_id}.")
            elif choice == "2":
                record = center.add_vehicle(ask("Customer ID: "), ask("Registration: "),
                                            ask("Model: "), ask("Kilometres: "))
                print(f"Added vehicle {record.vehicle_id}.")
            elif choice == "3":
                record = center.book_job(ask("Vehicle ID: "), ask("Complaint: "))
                print(f"Appointment booked. Job card: {record.job_id}.")
            elif choice == "4":
                print("1. Assign mechanic/labour  2. Add part  3. Update status")
                print("4. List jobs               5. Cancel pending appointment")
                action = ask("Choose: ")
                if action == "1":
                    job_id = ask("Job ID: ")
                    record = center.assign_mechanic(job_id, ask("Mechanic name: "), ask("Labour charge: "))
                    print(f"Assigned to {record.assigned_mechanic}; status is {record.status}.")
                elif action == "2":
                    job_id = ask("Job ID: ")
                    part = center.use_part(job_id, ask("Part ID: "), ask("Quantity: "))
                    print(f"Part used. Remaining stock: {part.quantity}.")
                elif action == "3":
                    job_id = ask("Job ID: ")
                    record = center.update_job_status(job_id, ask("New status: "))
                    print(f"Job status updated to {record.status}.")
                elif action == "4":
                    show(center.jobs.values())
                elif action == "5":
                    center.cancel_job(ask("Pending job ID to cancel: "))
                    print("Appointment cancelled.")
                else:
                    print("Invalid job option.")
            elif choice == "5":
                print("1. Add mechanic  2. List mechanics")
                if ask("Choose: ") == "1":
                    print(f"Added mechanic {center.add_mechanic(ask('Mechanic name: '))}.")
                else:
                    print("Mechanics:", ", ".join(sorted(center.mechanics)) or "None")
            elif choice == "6":
                print("1. Add part  2. Restock part  3. List stock")
                action = ask("Choose: ")
                if action == "1":
                    part = center.add_spare_part(ask("Part name: "), ask("Unit price: "), ask("Quantity: "))
                    print(f"Added part {part.part_id}.")
                elif action == "2":
                    part = center.restock_part(ask("Part ID: "), ask("Quantity to add: "))
                    print(f"Stock is now {part.quantity}.")
                elif action == "3":
                    show(center.spare_parts.values())
                else:
                    print("Invalid parts option.")
            elif choice == "7":
                print("1. Generate invoice  2. View invoice history")
                if ask("Choose: ") == "1":
                    invoice = center.generate_invoice(ask("Completed job ID: "))
                    print(f"Invoice {invoice.invoice_id}: labour ${invoice.labour_charge:.2f} + "
                          f"parts ${invoice.parts_total:.2f} = ${invoice.grand_total:.2f}")
                else:
                    show(center.invoices.values())
            elif choice == "8":
                print("1. Monthly revenue  2. Jobs by status  3. Parts usage  4. Parts stock")
                action = ask("Choose: ")
                if action == "1":
                    month = ask("Month (YYYY-MM): ")
                    print(f"Revenue for {month}: ${reports.monthly_revenue(month):.2f}")
                elif action == "2":
                    status = ask("Status (Pending/In Progress/Completed, or blank for all): ")
                    show(reports.jobs_by_status(status.title() if status else None))
                elif action == "3":
                    print("Frequently used parts:", reports.parts_usage() or "No parts used yet.")
                elif action == "4":
                    show(center.spare_parts.values())
                else:
                    print("Invalid report option.")
            elif choice == "9":
                print("1. Customer ID/phone  2. Vehicle registration")
                if ask("Choose: ") == "1":
                    show(center.search_customer(ask("Customer ID or phone: ")))
                else:
                    show(center.search_vehicle(ask("Registration: ")))
            elif choice == "10":
                for title, items in (("Customers", center.customers.values()),
                                     ("Vehicles", center.vehicles.values()),
                                     ("Jobs", center.jobs.values()),
                                     ("Spare parts", center.spare_parts.values()),
                                     ("Invoices", center.invoices.values())):
                    print(f"\n{title}:")
                    show(items)
            elif choice == "11":
                print("Goodbye.")
                break
            else:
                print("Choose a number from 1 to 11.")
        except (ValueError, OSError) as error:
            print(f"Error: {error}")


def main():
    try:
        center = ServiceCenter()
        print("Welcome to the Vehicle Service Center.")
        run_menu(center)
    except (ValueError, OSError) as error:
        print(f"Could not start the application: {error}")


if __name__ == "__main__":
    main()