"""Expense Tracker CLI - track personal expenses stored in a JSON file.

Usage:
    python expense_tracker.py add 12.50 Food "Lunch"
    python expense_tracker.py list
    python expense_tracker.py search lunch
    python expense_tracker.py summary
    python expense_tracker.py monthly 2026-11
    python expense_tracker.py monthly
    python expense_tracker.py export expenses.csv
    python expense_tracker.py export nov.csv 2026-11
    python expense_tracker.py budget set Food 5000
    python expense_tracker.py budget
    python expense_tracker.py budget show 2026-11
    python expense_tracker.py budget remove Food
"""
import argparse
import csv
import json
import os
import re
import sys
from datetime import date


class ExpenseTracker:
    """Stores expenses as JSON and provides add/list/summary operations."""

    def __init__(self, storage_path="expenses.json"):
        self.storage_path = storage_path
        self.expenses, self.budgets = self._load()

    def _load(self):
        """Return (expenses, budgets).

        Storage holds {"expenses": [...], "budgets": {category: amount}}.
        Files written before budgets existed hold a plain expense list
        and load with no budgets.
        """
        if not os.path.exists(self.storage_path):
            return [], {}
        with open(self.storage_path, "r", encoding="utf-8") as fh:
            try:
                data = json.load(fh)
            except json.JSONDecodeError:
                return [], {}
        if isinstance(data, list):
            return data, {}
        if isinstance(data, dict):
            expenses = data.get("expenses", [])
            budgets = data.get("budgets", {})
            if not isinstance(expenses, list) or not isinstance(budgets, dict):
                return [], {}
            return expenses, budgets
        return [], {}

    def _save(self):
        with open(self.storage_path, "w", encoding="utf-8") as fh:
            json.dump({"expenses": self.expenses, "budgets": self.budgets}, fh, indent=2)

    def add(self, amount, category, note="", on=None):
        try:
            amount = round(float(amount), 2)
        except (TypeError, ValueError):
            raise ValueError("Amount must be a number.")
        if amount <= 0:
            raise ValueError("Amount must be greater than zero.")
        if not category or not str(category).strip():
            raise ValueError("Category is required.")
        entry = {
            "amount": amount,
            "category": str(category).strip(),
            "note": str(note).strip(),
            "date": (on or date.today()).isoformat(),
        }
        self.expenses.append(entry)
        self._save()
        return entry

    def list_all(self):
        return list(self.expenses)

    def search(self, query):
        """Return expenses whose category or note contains query.

        Matching is case-insensitive; results keep their stored order.
        """
        if not query or not str(query).strip():
            raise ValueError("Search text is required.")
        needle = str(query).strip().lower()
        return [
            e for e in self.expenses
            if needle in e["category"].lower() or needle in e["note"].lower()
        ]

    def total(self):
        return round(sum(e["amount"] for e in self.expenses), 2)

    def total_by_category(self):
        totals = {}
        for e in self.expenses:
            totals[e["category"]] = round(totals.get(e["category"], 0) + e["amount"], 2)
        return totals

    def monthly_summary(self, month=None):
        """Return totals for one month ("YYYY-MM", defaults to the current month).

        Result: {"month", "total", "count", "by_category"}.
        """
        if month is None:
            month = date.today().strftime("%Y-%m")
        if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", str(month)):
            raise ValueError("Month must be in YYYY-MM format, e.g. 2026-11.")
        entries = [e for e in self.expenses if e["date"].startswith(month)]
        by_category = {}
        for e in entries:
            by_category[e["category"]] = round(
                by_category.get(e["category"], 0) + e["amount"], 2
            )
        return {
            "month": month,
            "total": round(sum(e["amount"] for e in entries), 2),
            "count": len(entries),
            "by_category": by_category,
        }

    def set_budget(self, category, amount):
        """Set a monthly spending cap for one category. Returns the cap."""
        try:
            amount = round(float(amount), 2)
        except (TypeError, ValueError):
            raise ValueError("Budget must be a number.")
        if amount <= 0:
            raise ValueError("Budget must be greater than zero.")
        if not category or not str(category).strip():
            raise ValueError("Category is required.")
        category = str(category).strip()
        self.budgets[category] = amount
        self._save()
        return amount

    def remove_budget(self, category):
        """Drop a category's budget. Returns True when one existed."""
        if category in self.budgets:
            del self.budgets[category]
            self._save()
            return True
        return False

    def budget_status(self, month=None):
        """Spending against every budget for one month ("YYYY-MM").

        Returns [{"category", "budget", "spent", "remaining", "over"}],
        sorted by category. "remaining" goes negative when over budget.
        """
        if month is None:
            month = date.today().strftime("%Y-%m")
        if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", str(month)):
            raise ValueError("Month must be in YYYY-MM format, e.g. 2026-11.")
        summary = self.monthly_summary(month)
        spent = summary["by_category"]
        status = []
        for category in sorted(self.budgets):
            budget = self.budgets[category]
            used = round(spent.get(category, 0), 2)
            status.append({
                "category": category,
                "budget": budget,
                "spent": used,
                "remaining": round(budget - used, 2),
                "over": used > budget,
            })
        return status

    def export_csv(self, path, month=None):
        """Write expenses to a CSV file (header: date,amount,category,note).

        When month ("YYYY-MM") is given, only that month's expenses are
        exported. Returns the number of expenses written.
        """
        if month is not None and not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", str(month)):
            raise ValueError("Month must be in YYYY-MM format, e.g. 2026-11.")
        entries = self.expenses
        if month is not None:
            entries = [e for e in entries if e["date"].startswith(month)]
        with open(path, "w", encoding="utf-8", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow(["date", "amount", "category", "note"])
            for e in entries:
                writer.writerow([e["date"], f"{e['amount']:.2f}", e["category"], e["note"]])
        return len(entries)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Track personal expenses from the command line.")
    parser.add_argument("--file", default="expenses.json", help="Path to the JSON storage file.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_add = sub.add_parser("add", help="Add an expense.")
    p_add.add_argument("amount", type=float)
    p_add.add_argument("category")
    p_add.add_argument("note", nargs="?", default="")

    sub.add_parser("list", help="List all expenses.")

    p_search = sub.add_parser("search", help="Search expenses by category or note text.")
    p_search.add_argument("query", help="Text to look for (case-insensitive).")
    sub.add_parser("summary", help="Show totals overall and per category.")

    p_monthly = sub.add_parser("monthly", help="Show totals for one month (YYYY-MM).")
    p_monthly.add_argument("month", nargs="?", default=None,
                           help="Month as YYYY-MM; defaults to the current month.")

    p_budget = sub.add_parser("budget", help="Monthly budgets per category.")
    budget_sub = p_budget.add_subparsers(dest="budget_command")
    p_bset = budget_sub.add_parser("set", help="Set a monthly budget for a category.")
    p_bset.add_argument("category")
    p_bset.add_argument("amount", type=float)
    p_bremove = budget_sub.add_parser("remove", help="Remove a category's budget.")
    p_bremove.add_argument("category")
    p_bshow = budget_sub.add_parser("show", help="Show spending against budgets for a month.")
    p_bshow.add_argument("month", nargs="?", default=None,
                          help="Month as YYYY-MM (default: current month).")

    p_export = sub.add_parser("export", help="Export expenses to a CSV file.")
    p_export.add_argument("file", help="Path to write the CSV file to.")
    p_export.add_argument("month", nargs="?", default=None,
                          help="Only export one month (YYYY-MM); defaults to all expenses.")

    args = parser.parse_args(argv)
    tracker = ExpenseTracker(args.file)

    if args.command == "add":
        try:
            entry = tracker.add(args.amount, args.category, args.note)
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        print(f"Added: {entry['amount']:.2f} [{entry['category']}] {entry['note']}".rstrip())
    elif args.command == "list":
        if not tracker.list_all():
            print("No expenses recorded yet.")
        for e in tracker.list_all():
            print(f"{e['date']}  {e['amount']:>8.2f}  {e['category']:<15} {e['note']}".rstrip())
    elif args.command == "search":
        try:
            matches = tracker.search(args.query)
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        if not matches:
            print(f"No expenses match '{args.query}'.")
        for e in matches:
            print(f"{e['date']}  {e['amount']:>8.2f}  {e['category']:<15} {e['note']}".rstrip())
        if matches:
            total = round(sum(e["amount"] for e in matches), 2)
            print(f"{len(matches)} match(es), total {total:.2f}.")
    elif args.command == "summary":
        print(f"Total spent: {tracker.total():.2f} across {len(tracker.list_all())} expense(s).")
        for category, amount in sorted(tracker.total_by_category().items()):
            print(f"  {category:<15} {amount:.2f}")
    elif args.command == "monthly":
        try:
            result = tracker.monthly_summary(args.month)
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        print(f"{result['month']}: {result['total']:.2f} across "
              f"{result['count']} expense(s).")
        for category, amount in sorted(result["by_category"].items()):
            print(f"  {category:<15} {amount:.2f}")
    elif args.command == "budget":
        if args.budget_command == "set":
            try:
                amount = tracker.set_budget(args.category, args.amount)
            except ValueError as exc:
                print(f"Error: {exc}", file=sys.stderr)
                return 1
            print(f"Budget set: {args.category} — {amount:.2f} per month.")
        elif args.budget_command == "remove":
            if tracker.remove_budget(args.category):
                print(f"Budget removed for {args.category}.")
            else:
                print(f"No budget set for {args.category}.")
        else:
            month = args.month if args.budget_command == "show" else None
            try:
                status = tracker.budget_status(month)
            except ValueError as exc:
                print(f"Error: {exc}", file=sys.stderr)
                return 1
            if not status:
                print("No budgets set yet. Use: budget set <category> <amount>")
            shown_month = month or date.today().strftime("%Y-%m")
            for row in status:
                flag = "OVER BUDGET" if row["over"] else f"{row['remaining']:.2f} left"
                print(f"  {row['category']:<15} spent {row['spent']:>8.2f} / "
                      f"{row['budget']:.2f}  {flag}")
            if status:
                print(f"Budgets for {shown_month}.")
    elif args.command == "export":
        try:
            count = tracker.export_csv(args.file, args.month)
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        print(f"Exported {count} expense(s) to {args.file}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
