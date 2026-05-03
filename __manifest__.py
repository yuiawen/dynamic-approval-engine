{
    'name': 'Dynamic Approval Engine',
    'version': '18.0.1.0.0',
    'category': 'Tools',
    'summary': 'Centralized Approval Workflow Engine - Core Module',
    'description': """
        Approval middleware yang bisa di-inject ke model apapun.
        - Data-driven approval routing
        - Hierarchy-aware approver resolution
        - Zero-code maintenance
        
        MODULE INI TANPA UI - UI dibangun terpisah oleh Frontend Team
    """,
    'author': 'Your Company',
    'website': 'https://yourcompany.com',
    'license': 'LGPL-3',
    'depends': ['base', 'hr', 'mail'],
    'data': [
        # Security (HARUS URUT!)
        'security/security.xml',
        'security/ir.model.access.csv',
        'security/approval_rules.xml',
        'wizards/approval_rejection_wizard_views.xml',
        
        # Views
        'views/approval_category_views.xml',
        'views/approval_config_views.xml',
        'views/approval_request_views.xml',
        'views/menus.xml',
    ],
    'demo': [],
    'installable': True,
    'application': False, 
    'auto_install': False,
}

## 🔧 **COMMUNICATION PROTOCOL**

### **Daily Standup (Async via Chat):**
# **Format:**
# ```
# ✅ DONE kemarin: [list]
# 🔄 DOING hari ini: [list]
# ⚠️ BLOCKER: [jika ada]