{
    'name': 'Supplier Cost Guard',
    'version': '19.0.2.0.0',
    'summary': 'Spot price changes on RFQs, review extra costs and compare suppliers',
    'description': """
Supplier Cost Guard for Purchase
================================
Review net purchase prices against comparable confirmed orders while editing
a quotation. Trace every reference, set company or product thresholds, and
request approval when costs rise. Compare suppliers, simulate target margins,
and investigate monthly spending using the dashboard and exportable history.
    """,
    'author': 'Jordi Casanova',
    'website': 'https://jordismt.github.io/Jcasol',
    'category': 'Supply Chain/Purchase',
    'license': 'OPL-1',
    'depends': ['purchase'],
    'external_dependencies': {'python': ['xlsxwriter']},
    'data': [
        'security/ir.model.access.csv',
        'security/rules.xml',
        'data/cron.xml',
        'views/review.xml',
        'views/history.xml',
        'views/compare.xml',
        'views/policy.xml',
        'views/purchase_order_views.xml',
        'report/costs.xml',
        'views/menu.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'jcs_supplier_cost_guard/static/src/dashboard.js',
            'jcs_supplier_cost_guard/static/src/dashboard.xml',
            'jcs_supplier_cost_guard/static/src/dashboard.scss',
        ],
    },
    'price': 89.0,
    'currency': 'EUR',
    'images': ['static/description/overview.png'],
    'installable': True,
    'application': False,
    'auto_install': False,
}
