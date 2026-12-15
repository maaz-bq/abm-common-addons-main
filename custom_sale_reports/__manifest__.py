# -*- coding: utf-8 -*-
{
    "name": "Custom Sale Reports",
    "version": "13.0.1.0.0",
    "category": "Sales",
    "summary": "Sales Person Target Vs Achievement, Dealer Sales Target Vs "
               "Achivement, Customer Monthly Sales, Targeted Vs Actual Sales, "
               "Credit Limit & Due, Dealer Customer Wise Credit Limit Due "
               "& Monthly Sales, Dealer Wise Total Collection and Dealer "
               "Wise Yearly Tunrover, Dealer Sales Month to Month (Excel)",
    "description": """
Custom Sale Reports
===================
Sales Person Wise Target Vs Achievement with Variance.

One row per Sales Officer with Target, Achievement, %.Ach and Variance
repeated for every period bucket. A bucket spans whole calendar months, from
the first day of its first month to the last day of its final month.

Individual Customer Sales for Each Month.

One row per customer with the Net Sales of every calendar month of the selected
year and a Grand Total column.

Targeted Sales Vs Actual Sales (Variance & Achievement).

One row per calendar month of the selected year with the Sales Target, the
target references behind it, the actual sales, the achieved percentage and the
variance.

Credit limit & Due Report.

One row per customer with its Customer Type, Marketing Team Lead, Credit Limit,
the Net Sales of the selected month range, the monthly average of those sales
and the outstanding due amount.

Dealer Customer Wise Credit Limit , Due & Monthly Sales.

One row per customer with Credit Limit, the Net Sales of the selected month
range, the monthly average of those sales and the outstanding due amount.

Dealer wise total collection report against the sales in each period(month).

One row per dealer with its Team Leader and the Total Sales / Total Collection
of every calendar month the selected date range touches, plus the same pair for
the whole period.

Dealer Wise Yearly Tunrover.

One row per calendar month with the Net Sales of two freely chosen years, their
variance and the growth percentage between them.

Dealer Sales Month to Month.

One row per calendar month with the Net Sales of two freely chosen years and the
absolute growth between them, using the same Net Sales definition as the Zone
Wise Sales Report.
""",
    "author": "Binary Quest Limited",
    "website": "https://www.binaryquest.com",
    "depends": [
        "sale",
        "account",
        "hr",
        "base_accounting_kit",
        "custom_common_settings",
        "custom_sale",
        "sales_zone",
        "sales_designation",
        "zone_wise_sales_target",
    ],
    "data": [
        "security/ir.model.access.csv",
        "views/sales_person_target_achievement_wizard_views.xml",
        "views/individual_customer_monthly_sales_wizard_views.xml",
        "views/targeted_vs_actual_sales_wizard_views.xml",
        "views/credit_limit_due_report_wizard_views.xml",
        "views/dealer_customer_wise_credit_limit_due_monthly_sales_wizard_views.xml",
        "views/dealer_wise_collection_report_wizard_views.xml",
        "views/dealer_sales_target_achievement_wizard_views.xml",
        "views/dealer_wise_yearly_turnover_wizard_views.xml",
        "views/dealer_sales_month_to_month_wizard_views.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
