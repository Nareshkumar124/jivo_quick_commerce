from django.urls import path

from apps.ops_console import (
    csp,
    delivery_ops_views,
    dispatch_views,
    live_map,
    mfa,
    new_customers,
    new_order_views,
    order_list,
    order_payments,
    order_views,
    profit_views,
    report_views,
    saved_customers,
    store_management_views,
    support_views,
    views,
)

app_name = "ops"

sm_views = store_management_views
urlpatterns = [
    # Store management (ADR 0004 §4; Super Admin only)
    path("store-management/prices/", sm_views.prices, name="prices"),
    path("store-management/prices/<int:variant_id>/", sm_views.price_set, name="price-set"),
    path("store-management/offers/", sm_views.offers, name="offers"),
    path(
        "store-management/offers/stores/<int:store_id>/buy-n-get-1/",
        sm_views.offer_volume,
        name="offer-volume",
    ),
    path("store-management/offers/rewards/", sm_views.offer_rewards, name="offer-rewards"),
    path("store-management/offers/coupons/add/", sm_views.coupon_add, name="coupon-add"),
    path(
        "store-management/offers/coupons/<int:coupon_id>/edit/",
        sm_views.coupon_edit,
        name="coupon-edit",
    ),
    path(
        "store-management/offers/coupons/<int:coupon_id>/active/",
        sm_views.coupon_active,
        name="coupon-active",
    ),
    path("store-management/delivery/", sm_views.delivery, name="delivery"),
    path("store-management/delivery/add/", sm_views.pincode_add, name="pincode-add"),
    path(
        "store-management/delivery/<int:pincode_id>/edit/",
        sm_views.pincode_edit,
        name="pincode-edit",
    ),
    path(
        "store-management/delivery/<int:pincode_id>/active/",
        sm_views.pincode_active,
        name="pincode-active",
    ),
    path("", views.dashboard, name="dashboard"),
    path("dashboard/customer-kpis/", views.dashboard_customer_kpis, name="dashboard-kpis"),
    path("dashboard/signups/", views.dashboard_signups, name="dashboard-signups"),
    path("dashboard/operations/", views.dashboard_operations, name="dashboard-operations"),
    path("dashboard/orders/", views.dashboard_orders_partial, name="dashboard-orders"),
    # Profit & loss (ADR 0005, 05 §1.7; Super Admin only)
    path("profit/", profit_views.pnl_page, name="profit"),
    path("profit/margins/", profit_views.margins_page, name="profit-margins"),
    path("profit/costs/", profit_views.costs_page, name="costs"),
    path("profit/costs/import/", profit_views.cost_import, name="cost-import"),
    path("profit/costs/template.csv", profit_views.cost_template, name="cost-template"),
    path("profit/costs/<int:variant_id>/", profit_views.cost_history_page, name="cost-history"),
    path("profit/costs/<int:variant_id>/set/", profit_views.cost_set, name="cost-set"),
    path("profit/purchases/", profit_views.purchases_page, name="purchases"),
    # Reports (05 §4, P7)
    path("reports/", report_views.index, name="reports"),
    path(
        "reports/exports/<int:export_id>/download/",
        report_views.export_download,
        name="report-export-download",
    ),
    path("reports/<slug:slug>/", report_views.report, name="report"),
    path("reports/<slug:slug>/export/", report_views.report_export, name="report-export"),
    # Support ticket console (05 §2 Support, §3 "Support tickets", P7)
    path("support/", support_views.ticket_list, name="support"),
    path("support/tickets/", support_views.ticket_list_partial, name="support-tickets"),
    path("support/tickets/<int:ticket_id>/", support_views.ticket_detail, name="support-ticket"),
    path(
        "support/tickets/<int:ticket_id>/canned/",
        support_views.canned_reply,
        name="support-canned-reply",
    ),
    path(
        "support/tickets/<int:ticket_id>/attachments/<str:key>/",
        support_views.attachment,
        name="support-attachment",
    ),
    path(
        "support/tickets/<int:ticket_id>/<slug:action>/",
        support_views.ticket_action,
        name="support-ticket-action",
    ),
    # Staff two-step sign-in (H2) and CSP reports (L7)
    path("mfa/setup/", mfa.setup, name="mfa-setup"),
    path("mfa/verify/", mfa.verify, name="mfa-verify"),
    path("mfa/recovery/", mfa.recovery, name="mfa-recovery"),
    path("csp-report/", csp.csp_report, name="csp-report"),
    # All orders (read only; orders.view_order, store-scoped)
    path("orders/", order_list.order_list, name="order-list"),
    path("orders/rows/", order_list.order_list_rows, name="order-list-rows"),
    # Manual orders (05 §1.6, 08 §2.2 T2s / T15)
    path("orders/new/", new_order_views.new_order_page, name="new-order"),
    path("orders/new/bill/", new_order_views.new_order_bill, name="new-order-bill"),
    path("orders/new/products/", new_order_views.new_order_products, name="new-order-products"),
    path("orders/new/customer/", new_order_views.new_order_customer, name="new-order-customer"),
    path("orders/new/riders/", new_order_views.new_order_riders, name="new-order-riders"),
    path(
        "orders/new/saved-customers/",
        new_order_views.new_order_saved_customers,
        name="new-order-saved-customers",
    ),
    # Customer ledger (08 §2.2, DL-88): payments on pay-later orders, saved customers
    path("orders/<int:order_id>/payments/", order_payments.order_payments, name="order-payments"),
    path(
        "orders/<int:order_id>/payments/<int:payment_id>/reverse/",
        order_payments.payment_reverse,
        name="order-payment-reverse",
    ),
    path(
        "orders/<int:order_id>/payments/refund/",
        order_payments.payment_refund,
        name="order-payment-refund",
    ),
    path("customers/", saved_customers.customer_list, name="customer-list"),
    path("customers/rows/", saved_customers.customer_list_rows, name="customer-list-rows"),
    path("customers/new/", saved_customers.customer_new, name="customer-new"),
    # App sign-ups in a date range, with an Excel download (user request 2026-12-18)
    path("customers/new-customers/", new_customers.new_customers_page, name="new-customers"),
    path("customers/<int:customer_id>/edit/", saved_customers.customer_edit, name="customer-edit"),
    path(
        "customers/<int:customer_id>/ledger/",
        saved_customers.customer_ledger,
        name="customer-ledger",
    ),
    path(
        "customers/<int:customer_id>/ledger.csv",
        saved_customers.customer_ledger_csv,
        name="customer-ledger-csv",
    ),
    path("orders/<int:order_id>/complete/", new_order_views.order_complete, name="order-complete"),
    # Live order board (05 §1.2)
    path("orders/live/", order_views.live_board, name="live-board"),
    path("orders/live/columns/", order_views.live_board_columns, name="live-board-columns"),
    path("orders/<int:order_id>/cancel/", order_views.board_cancel, name="board-cancel"),
    # Live delivery monitoring (05 §1.4 rider map, T-821)
    path("riders/map/", live_map.live_map, name="live-map"),
    path("riders/map/data/", live_map.live_map_data, name="live-map-data"),
    path(
        "riders/map/orders/<int:order_id>/route/",
        live_map.live_map_route,
        name="live-map-route",
    ),
    # Dispatch (05 §1.4, slice 5.3)
    path("dispatch/", dispatch_views.dispatch_board, name="dispatch"),
    path("dispatch/board/", dispatch_views.dispatch_board_partial, name="dispatch-board"),
    path("dispatch/tasks/<int:task_id>/", dispatch_views.task_detail, name="dispatch-task"),
    path(
        "dispatch/tasks/<int:task_id>/panel/",
        dispatch_views.task_detail_partial,
        name="dispatch-task-panel",
    ),
    path(
        "dispatch/tasks/<int:task_id>/assign/", dispatch_views.task_assign, name="dispatch-assign"
    ),
    path(
        "dispatch/tasks/<int:task_id>/unassign/",
        dispatch_views.task_unassign,
        name="dispatch-unassign",
    ),
    path("dispatch/tasks/<int:task_id>/retry/", dispatch_views.task_retry, name="dispatch-retry"),
    # Slice 5.4 (DL-61 a; apps/ops_console/delivery_ops*.py)
    path(
        "dispatch/tasks/<int:task_id>/unlock-pickup/",
        delivery_ops_views.task_unlock_pickup,
        name="dispatch-unlock-pickup",
    ),
    path(
        "dispatch/tasks/<int:task_id>/unlock-otp/",
        delivery_ops_views.task_unlock_otp,
        name="dispatch-unlock-otp",
    ),
    path("dispatch/tasks/<int:task_id>/fail/", delivery_ops_views.task_fail, name="dispatch-fail"),
    path(
        "dispatch/riders/<int:rider_id>/offline/",
        delivery_ops_views.rider_force_offline,
        name="dispatch-force-offline",
    ),
    # Cash deposits (05 §1.5) and payouts (05 §2), slice 5.4
    path("cash/", delivery_ops_views.cash_index, name="cash"),
    path("cash/riders/", delivery_ops_views.cash_partial, name="cash-riders"),
    path(
        "cash/riders/<int:rider_id>/deposit/",
        delivery_ops_views.cash_deposit,
        name="cash-deposit",
    ),
    path("payouts/", delivery_ops_views.payouts_index, name="payouts"),
    path("payouts/list/", delivery_ops_views.payouts_partial, name="payouts-list"),
    path("payouts/create/", delivery_ops_views.payouts_create, name="payouts-create"),
    path(
        "payouts/<int:payout_id>/paid/",
        delivery_ops_views.payout_mark_paid,
        name="payout-paid",
    ),
    path("payouts/<int:payout_id>/void/", delivery_ops_views.payout_void, name="payout-void"),
    # Store packing console (05 §1.3)
    path("store/", order_views.store_index, name="packing-index"),
    path("store/<str:code>/", order_views.packing_console, name="packing"),
    # Returns (05 §1.3, 08 T14)
    path("store/<str:code>/returns/", dispatch_views.store_returns, name="store-returns"),
    path(
        "store/<str:code>/returns/list/",
        dispatch_views.store_returns_partial,
        name="store-returns-list",
    ),
    path(
        "store/<str:code>/orders/<int:order_id>/return/",
        dispatch_views.store_receive_return,
        name="store-receive-return",
    ),
    path("store/<str:code>/queues/", order_views.packing_queue, name="packing-queues"),
    path("store/<str:code>/accepting/", order_views.packing_accepting, name="packing-accepting"),
    path(
        "store/<str:code>/orders/<int:order_id>/unavailable/",
        order_views.packing_unavailable,
        name="packing-unavailable",
    ),
    path(
        "store/<str:code>/orders/<int:order_id>/cancel/",
        order_views.packing_cancel,
        name="packing-cancel",
    ),
    path(
        "store/<str:code>/orders/<int:order_id>/no-rider/",
        order_views.packing_no_rider,
        name="packing-no-rider",
    ),
    path(
        "store/<str:code>/orders/<int:order_id>/delivery-time/",
        order_views.packing_eta,
        name="packing-eta",
    ),
    path(
        "store/<str:code>/orders/<int:order_id>/slip/",
        order_views.packing_slip,
        name="packing-slip",
    ),
    path(
        "store/<str:code>/orders/<int:order_id>/<slug:step>/",
        order_views.packing_step,
        name="packing-step",
    ),
]
