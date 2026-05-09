import type { OshContent } from '@restauro/osh'

/**
 * Help content for every Restauro screen.
 * Keys match the React Router route paths defined in App.tsx.
 * Dynamic segments use the "/*" wildcard suffix.
 *
 * When you add a new route in App.tsx, add a matching entry here.
 */
const restauroHelp: OshContent = {
  '/dashboard': {
    title: 'Dashboard',
    summary:
      "Today's real-time snapshot of your restaurant's performance — open tables, active orders, sales totals, and quick links to pending actions.",
    tips: [
      {
        title: 'Live Updates',
        body: 'Sales and table status refresh automatically. No need to reload the page.',
      },
      {
        title: 'Pending Actions',
        body: 'Badges on tiles (e.g. "3 invoices awaiting approval") take you directly to that queue.',
      },
      {
        title: 'Restaurant Selector',
        body: 'Multi-location chains: use the restaurant picker in the header to switch context. All data, shifts, and reports are location-scoped.',
      },
    ],
  },

  // ── Menu ──────────────────────────────────────────────────────────────────

  '/menu/versions': {
    title: 'Menu Versions',
    summary:
      'History of all menu versions for this restaurant. Each intake creates a draft; only one version can be active at a time.',
    tips: [
      {
        title: 'Version Lifecycle',
        body: 'Versions flow: draft → active → archived. Activating a new version automatically archives the current active one.',
      },
      {
        title: 'Who Can Activate',
        body: 'Only users with the Owner role can activate a menu version. Managers can approve intakes but not publish.',
      },
      {
        title: 'QR Code',
        body: "Click the QR icon on the active version to download a PNG for your table tents. The public menu URL is /menu/{slug} — no login required.",
      },
    ],
  },

  '/menu/intake': {
    title: 'Menu Intake',
    summary:
      'Submit a new menu for AI parsing and validation. Paste text directly, upload a PDF (up to 20 MB), scrape a URL, or upload a photo of your printed menu.',
    tips: [
      {
        title: 'Best Input Quality',
        body: 'Plain text gives the most accurate parse. PDFs work well for structured menus. URL scraping works on plain HTML pages — Toast, Square, Yelp, and DoorDash block it.',
      },
      {
        title: 'Without an API Key',
        body: 'If ANTHROPIC_API_KEY is not configured, the system uses a rule-based fallback that extracts category, item, and price structure from plain text.',
      },
      {
        title: 'After Submitting',
        body: 'Parsing runs in the background via Celery. You will be redirected to the validation page automatically — status updates as parsing progresses.',
      },
      {
        title: 'Re-submitting',
        body: 'You can submit a new intake at any time. Each creates a separate draft version — your current active menu is untouched until you activate the new one.',
      },
    ],
  },

  '/menu/intake/*': {
    title: 'Menu Validation Review',
    summary:
      'Review what the AI (or fallback parser) extracted from your menu. Check the validation score, flags, and structured menu tree before approving.',
    tips: [
      {
        title: 'Validation Score',
        body: 'Scores above 80 indicate a clean parse. Lower scores mean the parser found ambiguities — review the flags list carefully.',
      },
      {
        title: 'Flags Are Non-Blocking',
        body: "Flags like 'missing allergen data' are informational. You can approve even with flags present.",
      },
      {
        title: 'Approve Creates a Draft',
        body: 'Approving creates a draft menu version with all parsed categories and items. You activate it separately from the Menu Versions page.',
      },
      {
        title: 'Parsed JSON',
        body: 'The full parsed structure is shown below the flags. Verify category names and prices before approving.',
      },
    ],
  },

  '/menu/versions/*': {
    title: 'Bill of Materials Review',
    summary:
      "Review and confirm ingredient bills of materials (BOMs) for each menu item. The BOM drives automatic inventory deduction when orders are marked 'served'.",
    tips: [
      {
        title: 'Chef Confirmation Required',
        body: "Chefs must mark each BOM line as confirmed before inventory deduction applies. Unconfirmed lines are skipped during deduction.",
      },
      {
        title: 'Unit Consistency',
        body: "Keep units consistent with your stock level entries — if stock is tracked in 'kg', the BOM quantity must also be in 'kg'.",
      },
      {
        title: 'Net Quantity',
        body: 'Enter the net (cooked/trimmed) quantity per portion, not the raw purchase weight. This is what gets deducted from inventory.',
      },
    ],
  },

  // ── Procurement ────────────────────────────────────────────────────────────

  '/procurement/calendar': {
    title: 'Procurement Calendar',
    summary:
      'Visual calendar of planned orders, deliveries, and reorder points for all ingredients. Helps coordinate ordering across multiple suppliers.',
    tips: [
      {
        title: 'Reorder Points',
        body: 'Items at or below their reorder threshold appear highlighted in red. Click to create a purchase order from the calendar view.',
      },
      {
        title: 'Supplier Lead Times',
        body: 'Lead times are factored into suggested order dates. Sysco is typically next-day; broadline distributors 2–3 days. Confirm with your rep.',
      },
      {
        title: 'Delivery Windows',
        body: 'Drag deliveries to adjust expected receipt dates if your supplier changes the schedule.',
      },
    ],
  },

  '/procurement/prices': {
    title: 'Price Comparison',
    summary:
      'Compare current ingredient prices across your configured suppliers. Highlights the lowest-price vendor for each item.',
    tips: [
      {
        title: 'Price Sync',
        body: 'Prices are fetched from supplier APIs when available, or entered manually via the update button. Stale prices (>7 days) are flagged.',
      },
      {
        title: 'Locking a Price',
        body: 'Create a purchase order directly from this screen to lock in a quoted price before it changes.',
      },
      {
        title: 'Price Alerts',
        body: 'Set a threshold per ingredient. You will be notified when a vendor price exceeds the threshold.',
      },
    ],
  },

  '/procurement/pos': {
    title: 'Purchase Orders',
    summary:
      'Create and track purchase orders sent to vendors — from draft through received.',
    tips: [
      {
        title: 'Auto-Receive',
        body: "When you mark a PO received on the Receiving page, stock levels update automatically based on the received quantities.",
      },
      {
        title: 'PO Numbers',
        body: 'Each PO gets a sequential number. Use this when matching vendor invoices in the Invoice Inbox.',
      },
      {
        title: 'Partial Orders',
        body: 'You can receive a PO partially — the remaining quantity stays open on the PO and shows on the receiving page.',
      },
    ],
  },

  // ── Inventory ──────────────────────────────────────────────────────────────

  '/inventory/live': {
    title: 'Stock Levels',
    summary:
      'Real-time view of all ingredient quantities on hand. Stock decrements automatically when orders are marked served.',
    tips: [
      {
        title: 'Manual Adjustment',
        body: "Manually adjust quantities to account for waste, theft, or shrinkage. All adjustments are logged with your user ID and timestamp.",
      },
      {
        title: 'Low Stock Alerts',
        body: 'Items below their reorder threshold appear in red. Click the row to jump to Procurement and create an order.',
      },
      {
        title: 'Deduction Timing',
        body: "Inventory only decrements when order status reaches 'served' — not when items are sent to kitchen. This prevents phantom deductions from voided items.",
      },
      {
        title: 'BOM Required',
        body: "Deduction only works for menu items with confirmed BOM lines. Items without a BOM won't decrement inventory.",
      },
    ],
  },

  '/inventory/receiving': {
    title: 'Receiving',
    summary:
      'Log incoming deliveries from vendors. Compare received quantities against purchase orders and flag discrepancies.',
    tips: [
      {
        title: 'Link to a PO',
        body: 'Link a delivery to an open purchase order to auto-close it and update stock in one action.',
      },
      {
        title: 'Short Deliveries',
        body: "Record partial receipts — the remaining quantity stays open on the PO and appears on next week's receiving list.",
      },
      {
        title: 'Temperature Log',
        body: 'Record temperature at receipt in the notes field for HACCP compliance. A future build will formalize this into a structured log.',
      },
      {
        title: 'Discrepancies',
        body: 'Flag quantity or quality discrepancies. Flagged receipts generate a vendor credit memo in Odoo.',
      },
    ],
  },

  '/inventory/waste': {
    title: 'Waste Log',
    summary:
      'Record food waste events by ingredient, quantity, and reason. Used for COGS variance analysis and ordering optimization.',
    tips: [
      {
        title: 'Reason Codes',
        body: "Use consistent reason codes — Spoilage, Over-Prep, Drop, Theft — to enable trend analysis across periods.",
      },
      {
        title: 'COGS Impact',
        body: 'Waste entries are factored into the nightly COGS variance calculation. High waste on a line item will show as a positive variance.',
      },
      {
        title: 'Who Should Log',
        body: 'Train all kitchen staff to log waste immediately. End-of-day reconciliation is less accurate than real-time logging.',
      },
    ],
  },

  // ── POS ───────────────────────────────────────────────────────────────────

  '/pos/floor-plan': {
    title: 'Floor Plan',
    summary:
      'Live view of all tables. Table colors show current status. Tap a table to view or manage its active order.',
    tips: [
      {
        title: 'Table Colors',
        body: 'Green = open, Yellow = seated (guests waiting to order), Blue = order sent to kitchen, Purple = food served, Red = dirty (needs bussing).',
      },
      {
        title: 'Open an Existing Order',
        body: 'Tap any seated/ordered/served table to view or add items to its current order.',
      },
      {
        title: 'New Party',
        body: 'Tap an open (green) table to create a new order and seat a party.',
      },
      {
        title: 'Mark Table Clean',
        body: "After bussing, tap a dirty (red) table and mark it clean to return it to open status.",
      },
    ],
  },

  '/pos/floor-plan/editor': {
    title: 'Floor Plan Editor',
    summary:
      'Drag tables to match your physical restaurant layout. Add new tables, set seat counts, and assign sections.',
    tips: [
      {
        title: 'Add Tables First',
        body: "Use the form to add tables by label and seat count before dragging them into position.",
      },
      {
        title: 'Sections',
        body: "Sections (Main, Bar, Patio) group tables for reporting and server assignment. Name them to match how your staff talks about the room.",
      },
      {
        title: 'Table Shape',
        body: "Toggle between square and round shape to match your actual furniture — affects how the table renders on the floor plan.",
      },
      {
        title: 'Save Required',
        body: 'Click Save after repositioning — changes are not auto-saved. Unsaved positions are lost on navigation.',
      },
    ],
  },

  '/pos/orders/*': {
    title: 'Order Entry',
    summary:
      "Add items to a table's order, apply modifiers, send to kitchen, apply discounts or comps, and take payment.",
    tips: [
      {
        title: 'Send to Kitchen',
        body: "Always tap 'Send to Kitchen' after adding items. Items are not transmitted to the KDS display until you do this.",
      },
      {
        title: 'Modifiers',
        body: 'Select a menu item then tap its modifier options to customize. Price deltas (extra charge or substitution) apply automatically to the total.',
      },
      {
        title: 'Void vs Comp',
        body: 'Void removes an item from the bill entirely and recalculates the total. Comp marks it as $0 but keeps it in the sales and waste report.',
      },
      {
        title: 'Comp PIN',
        body: 'Comping items over $20 (the comp_threshold) requires a manager PIN. Default is 1234; change it via MANAGER_COMP_PIN in .env.',
      },
      {
        title: 'Split Bill',
        body: "Use 'Split by Seat' for an even split across N guests, or 'Split by Item' to assign each item to a specific seat.",
      },
    ],
  },

  '/pos/kitchen': {
    title: 'Kitchen Display System',
    summary:
      'Real-time display of all active kitchen tickets. Receives order updates via WebSocket — no refresh needed. Tap items to mark in-prep or ready.',
    tips: [
      {
        title: 'WebSocket Connection',
        body: "The KDS maintains a persistent connection. A red indicator in the corner means disconnected — check your network or reload the page.",
      },
      {
        title: 'Mark Items Ready',
        body: "Tap an item ticket to mark it ready. When all items on a ticket are ready, the order auto-advances and the floor plan table turns purple.",
      },
      {
        title: 'Ticket Colors',
        body: 'White = pending, Yellow = in prep, Green = ready. Tickets older than 15 minutes pulse red to flag delays.',
      },
      {
        title: 'Offline Orders',
        body: 'If POS devices go offline, orders queue locally and sync via the offline sync API when reconnected. The KDS will receive them then.',
      },
    ],
  },

  '/pos/shift': {
    title: 'Shift Management',
    summary:
      'Open and close service shifts. Each shift tracks cash, orders, tips, comps, voids, and payment method breakdown.',
    tips: [
      {
        title: 'Opening Cash',
        body: "Enter the starting cash in the drawer when opening. This becomes the baseline for variance calculation at close.",
      },
      {
        title: 'One Shift at a Time',
        body: 'Only one shift can be open per restaurant simultaneously. Close the current shift before opening a new one.',
      },
      {
        title: 'Cash Variance',
        body: "The system calculates expected cash from all paid cash orders in the shift. Variance > $5 is flagged for manager review.",
      },
      {
        title: 'Shift Report',
        body: 'After closing, the shift report is available immediately. Download the PDF for EOD records.',
      },
    ],
  },

  '/pos/shifts/*': {
    title: 'Shift Report',
    summary:
      'Complete financial summary for a closed shift including gross sales, net sales, tips, comps, voids, and payment method breakdown.',
    tips: [
      {
        title: 'PDF Export',
        body: 'Download a formatted PDF report — suitable for EOD records, manager sign-off, and accounting reconciliation.',
      },
      {
        title: 'Top Items Sold',
        body: "The 'Top 5 Items Sold' section helps identify bestsellers. Use this weekly to inform menu placement decisions.",
      },
      {
        title: 'Reconcile Cash',
        body: "Compare 'Cash Collected' (system) with 'Closing Cash' (actual count) to identify any over/short.",
      },
    ],
  },

  // ── Finance ───────────────────────────────────────────────────────────────

  '/finance/dashboard': {
    title: 'Finance Dashboard',
    summary:
      "Today's financial snapshot — revenue vs. target, COGS, gross margin, and outstanding obligations due in the next 30 days.",
    tips: [
      {
        title: 'Revenue Updates Live',
        body: "Sales total updates every time an order closes. The gauge compares today's total to your average daily target.",
      },
      {
        title: 'Financial Obligations',
        body: 'Shows rent, loan payments, and other fixed costs due soon. Obligations are entered in Odoo and synced here.',
      },
      {
        title: 'Margin Alert',
        body: 'If gross margin drops below 60%, the card highlights in amber. This is an early warning for COGS or pricing issues.',
      },
    ],
  },

  '/finance/pnl': {
    title: 'Profit & Loss',
    summary:
      'Period P&L statement. Select a date range to see revenue, cost of goods, labor cost, and net income.',
    tips: [
      {
        title: 'Date Range',
        body: 'Use month-to-date, last month, or a custom range. The comparison toggle shows the same period from the previous year.',
      },
      {
        title: 'Labor Percentage',
        body: 'Labor as a % of revenue is shown alongside the dollar amount. Industry benchmark is 28–35% for full-service restaurants.',
      },
      {
        title: 'COGS Breakdown',
        body: 'COGS is split by category (Food, Beverage, Paper). Use this to identify which category is driving cost variance.',
      },
    ],
  },

  '/finance/cash-flow': {
    title: 'Cash Flow',
    summary:
      '13-week rolling cash flow projection. Shows weekly cash in (revenue + loans) vs. cash out (COGS, labor, rent, vendor payments).',
    tips: [
      {
        title: 'Actuals vs Projections',
        body: 'Past weeks show actuals pulled from closed orders and scheduled payments. Future weeks use historical averages and scheduled outflows.',
      },
      {
        title: 'Negative Weeks',
        body: 'Weeks projected negative are highlighted in red. Click a week to see the largest outflows driving the deficit.',
      },
      {
        title: 'Scheduled Payments',
        body: 'Vendor payments you schedule on the Vendor Payments page automatically appear as outflows in the projection.',
      },
    ],
  },

  '/finance/cogs-variance': {
    title: 'COGS Variance',
    summary:
      'Compares theoretical COGS (from menu item BOMs × units sold) against actual inventory movements. Variance reveals waste, theft, or BOM inaccuracies.',
    tips: [
      {
        title: 'Theoretical vs Actual',
        body: "Theoretical COGS is calculated from BOM quantities × menu items sold. Actual comes from inventory deductions and waste log entries.",
      },
      {
        title: 'High Variance Line Items',
        body: 'A variance > 5% on a line item suggests the BOM quantity is wrong, there is unrecorded waste, or theft. Investigate before adjusting.',
      },
      {
        title: 'Nightly Update',
        body: 'The variance snapshot is regenerated nightly by a Celery background task. Intraday changes are not reflected until the next run.',
      },
    ],
  },

  // ── Staff ─────────────────────────────────────────────────────────────────

  '/staff/timesheets': {
    title: 'Timesheets',
    summary:
      'Review and approve staff clock-in/out records. Edit entries for missed punches before running payroll.',
    tips: [
      {
        title: 'Missed Punches',
        body: "If a staff member forgot to clock out, their entry shows 'open'. Edit the clock-out time manually before approval.",
      },
      {
        title: 'Approve Before Payroll',
        body: 'Payroll only includes entries with status Approved. Unapproved entries are silently excluded from payroll calculations.',
      },
      {
        title: 'Tip Distribution',
        body: 'After approving a shift, use the Distribute Tips action to allocate pooled tips across server hours worked.',
      },
      {
        title: 'Clock-In PIN',
        body: "Staff clock in at the timeclock terminal using their 4-digit PIN — no app login or smartphone required.",
      },
    ],
  },

  // ── Invoices ──────────────────────────────────────────────────────────────

  '/invoices': {
    title: 'Invoice Inbox',
    summary:
      'All vendor invoices — uploaded manually or received via email integration. AI OCR extracts vendor, amount, due date, and line items automatically.',
    tips: [
      {
        title: 'Email Forwarding',
        body: "Configure your SendGrid inbound parse webhook to auto-import invoices. Forward any vendor email to your Restauro inbound address.",
      },
      {
        title: 'Review Before Approving',
        body: 'Check the extracted amount and due date match the physical invoice before approving — OCR is accurate but not infallible.',
      },
      {
        title: 'Owner Approval Threshold',
        body: 'Invoices above $500 (configurable via INVOICE_OWNER_THRESHOLD in .env) require owner approval. Managers will receive a 403 error on those.',
      },
      {
        title: 'Odoo Sync',
        body: "Approving an invoice creates a corresponding vendor bill in Odoo (account.move) for accounting. If Odoo is unreachable, the approval still succeeds — the Odoo record syncs on the next retry.",
      },
    ],
  },

  '/invoices/*': {
    title: 'Invoice Detail',
    summary:
      'Full view of a single vendor invoice including all extracted line items, OCR confidence, and approval history.',
    tips: [
      {
        title: 'Edit Extracted Fields',
        body: 'If OCR misread a field, click the field to edit it before approving. Changes are saved with your user ID.',
      },
      {
        title: 'Line Item Verification',
        body: 'Verify each line item amount — the sum must match the invoice total. Discrepancies block approval until resolved.',
      },
      {
        title: 'Payment Scheduling',
        body: 'After approval, use the Schedule Payment button to queue an ACH payment from the Vendor Payments screen.',
      },
    ],
  },

  // ── Payroll ───────────────────────────────────────────────────────────────

  '/payroll': {
    title: 'Payroll',
    summary:
      'Preview and run payroll for a pay period. Calculations are based on approved timesheet entries plus any manual adjustments.',
    tips: [
      {
        title: 'Always Preview First',
        body: 'Run Preview before Run — it shows calculated gross pay per employee without processing anything. Catch errors here.',
      },
      {
        title: 'Gusto Integration',
        body: "When GUSTO_API_KEY is configured, payroll syncs to Gusto automatically. Without a key, payroll runs in mock mode and records the run locally for records.",
      },
      {
        title: 'Approve Timesheets First',
        body: 'Payroll only includes timesheet entries with status Approved. Run timesheet approval on the Staff → Timesheets page before running payroll.',
      },
      {
        title: 'Pay Period',
        body: 'Select the exact pay period start and end dates. These must match your payroll schedule — bi-weekly, semi-monthly, or weekly.',
      },
    ],
  },

  // ── Vendor Payments ───────────────────────────────────────────────────────

  '/payments/vendor': {
    title: 'Vendor Payments',
    summary:
      'Schedule and track ACH payments to vendors. Links payments to approved invoices for a complete audit trail.',
    tips: [
      {
        title: 'Schedule vs Send',
        body: 'Scheduling a payment records the intent and the amount. Actual ACH transmission happens via Modern Treasury or Stripe ACH when configured in .env.',
      },
      {
        title: 'Mock Mode',
        body: "Without PAYMENT_PROVIDER set, payments are recorded as mock_scheduled — no money moves. Safe for testing.",
      },
      {
        title: 'Link a Bank Account First',
        body: "Use the 'Link Bank Account' button (Plaid) to verify your business checking account before scheduling live payments.",
      },
      {
        title: 'Cancel Before Initiated',
        body: "You can cancel a scheduled payment before it's in 'initiated' status. Once ACH is sent, contact your payment provider to reverse.",
      },
    ],
  },

  // ── Tax ───────────────────────────────────────────────────────────────────

  '/tax/calendar': {
    title: 'Tax Calendar',
    summary:
      'Upcoming sales tax filing deadlines. Due dates are calculated as the 20th of the month following each period end.',
    tips: [
      {
        title: 'Period Breakdown',
        body: 'Each row shows the tax collected for that period, the due date, and whether it has been marked filed.',
      },
      {
        title: 'Mark Filed',
        body: "After submitting your state sales tax return, click 'Mark Filed' to close the period. This is a manual step — Restauro does not file on your behalf.",
      },
      {
        title: 'Due Date Reminder',
        body: 'Periods approaching their due date within 7 days are highlighted in amber. Overdue periods show in red.',
      },
    ],
  },

  '/tax/remittance': {
    title: 'Tax Remittance',
    summary:
      'Detailed breakdown of sales tax collected by period. Used for preparing state sales tax returns.',
    tips: [
      {
        title: 'Auto-Generated',
        body: 'Monthly remittance records are generated by a Celery background task on the 1st of each month. You can also trigger generation manually.',
      },
      {
        title: 'Product Tax Codes',
        body: 'Configure Avalara or TaxJar product codes on the Tax Codes sub-page to enable automatic tax rate calculation by product category.',
      },
      {
        title: 'Export for Filing',
        body: 'Download the remittance report as CSV to give to your tax preparer or upload to your state tax portal.',
      },
      {
        title: 'Tax Provider',
        body: "Set TAX_PROVIDER=avalara or TAX_PROVIDER=taxjar in .env for real-time tax rate lookups. Without a key, a flat rate from the restaurant's tax_rate field applies.",
      },
    ],
  },
}

export default restauroHelp
