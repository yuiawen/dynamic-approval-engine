# Dynamic Approval Engine

<div align="center">

![Odoo Version](https://img.shields.io/badge/Odoo-18.0-714B67?style=flat-square&logo=odoo)
![License](https://img.shields.io/badge/license-LGPL--3-blue?style=flat-square)
![Python](https://img.shields.io/badge/python-3.10+-3776AB?style=flat-square&logo=python)
![Status](https://img.shields.io/badge/status-production-success?style=flat-square)

**Centralized, Data-Driven Approval Workflow Engine for Odoo**

</div>

---

## 📋 Table of Contents

- [Overview](#-overview)
- [Key Features](#-key-features)
- [Architecture](#-architecture)
- [Installation](#-installation)
- [Configuration](#-configuration)
- [Usage](#-usage)
- [Integration Guide](#-integration-guide)
- [Security](#-security)
- [API Reference](#-api-reference)
- [Project Structure](#-project-structure)
- [Development](#-development)
- [Troubleshooting](#-troubleshooting)
- [Contributing](#-contributing)
- [License](#-license)

---

## 🎯 Overview

**Dynamic Approval Engine** adalah modul inti yang menyediakan sistem approval workflow yang **fleksibel**, **dapat dikonfigurasi**, dan **dapat diintegrasikan** ke berbagai model Odoo tanpa perlu hardcode. Modul ini dirancang dengan arsitektur **middleware pattern** yang memungkinkan tim untuk menambahkan approval workflow ke model apapun hanya dengan inherit mixin.

### Business Value

- **Zero-Code Maintenance**: Konfigurasi approval routing melalui UI, tanpa perlu modifikasi kode
- **Hierarchy-Aware**: Otomatis resolve approver berdasarkan struktur organisasi (HR hierarchy)
- **Reusable**: Satu engine untuk semua kebutuhan approval di seluruh sistem
- **Audit Trail**: Complete history tracking untuk compliance dan audit
- **Scalable**: Support multi-step, multi-level approval dengan conditional routing

---

## ✨ Key Features

### 1. **Data-Driven Configuration**

- Konfigurasi approval routing
- Domain-based condition untuk routing yang fleksibel
- Support untuk conditional approval berdasarkan nilai field

### 2. **Hierarchical Approval**

- Integration dengan HR module untuk employee hierarchy
- Otomatis resolve approver berdasarkan level jabatan
- Support untuk delegation dan substitute approver

### 3. **Multi-Step Workflow**

- Sequential approval dengan multiple steps
- Conditional branching berdasarkan business logic
- Parallel approval support (coming soon)

### 4. **Audit & Compliance**

- Complete approval history dengan timestamp
- Role snapshot saat approval untuk audit trail
- Rejection reason tracking dengan wizard

### 5. **Notification & Activity**

- Email notification ke approver
- To-do activity creation di approver dashboard
- Chatter integration untuk communication trail

### 6. **Security & Access Control**

- Role-based access control (Manager, User)
- Record-level security rules
- Anti-bypass protection untuk direct database manipulation

---

## 🏗️ Architecture

### Component Diagram

```
┌─────────────────────────────────────────────────────────┐
│                   Business Models                        │
│  (Purchase Order, Leave Request, Reimbursement, etc.)   │
│                                                           │
│         ↓ inherits approval.mixin                        │
└─────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────┐
│              Approval Mixin (Abstract Model)             │
│  • action_request_approval()                             │
│  • action_approve_step()                                 │
│  • action_reject_step()                                  │
│  • approval_state field                                  │
└─────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────┐
│                  Approval Request                        │
│  • Manages workflow state                                │
│  • Process approval steps                                │
│  • Resolve approvers from config                         │
└─────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────┐
│              Approval Configuration                      │
│  • approval.category (model mapping)                     │
│  • approval.config (routing rules)                       │
│  • approval.config.line (step definition)                │
└─────────────────────────────────────────────────────────┘
```

### Data Flow

```
1. User submit document → action_request_approval()
2. Engine find matching config → find_for_record()
3. Create approval.request with initial step
4. Resolve approver from config line
5. Send notification & create activity
6. Approver action (approve/reject)
7. Process next step or finalize
8. Call final_method on source document
```

---

## 📦 Installation

### Prerequisites

- **Odoo 18.0** or higher
- **Python 3.10+**
- Odoo modules yang diperlukan:
  - `base`
  - `hr` (untuk hierarchical approval)
  - `mail` (untuk notification & chatter)

### Installation Steps

1. **Clone atau copy module** ke addons directory:

   ```bash
   cd /path/to/odoo/addons/custom
   # Module sudah berada di: dynamic_approval_engine/
   ```

2. **Update Apps List** di Odoo:

   ```
   Settings → Apps → Update Apps List
   ```

3. **Install Module**:

   ```
   Apps → Search "Dynamic Approval Engine" → Install
   ```

4. **Verify Installation**:
   ```
   Settings → Technical → Models → Search "approval.request"
   ```

---

## ⚙️ Configuration

### 1. Setup Approval Category

Category mendefinisikan model mana yang akan menggunakan approval workflow.

**Path**: `Settings → Technical → Approval Categories`

```python
# Example: Create category for Purchase Order
Name: Purchase Order Approval
Model: purchase.order
Active: True
```

### 2. Create Approval Configuration

Configuration mendefinisikan **siapa yang approve**, **berapa step**, dan **kondisi routing**.

**Path**: `Settings → Technical → Approval Configurations`

#### Basic Configuration

```python
Name: PO Approval Standard
Category: Purchase Order Approval
Domain Condition: []  # Apply to all records
Active: True
Allow Self Approve: False
Final Method: action_confirm  # Method to call after all approvals
```

#### Advanced Domain Example

```python
# Only for amount > 10000
Domain Condition: [('amount_total', '>', 10000)]

# Only for specific vendor
Domain Condition: [('partner_id.name', 'ilike', 'Vendor ABC')]

# Complex condition
Domain Condition: [
    '|',
    ('amount_total', '>', 50000),
    ('partner_id.country_id.code', '=', 'US')
]
```

### 3. Define Approval Steps (Lines)

Setiap configuration memiliki multiple lines untuk multi-step approval.

**Path**: Edit Configuration → Approval Lines tab

#### Example: 3-Level Approval

**Step 1: Supervisor**

```python
Sequence: 1
Level: 1
Approver Type: manager_employee_id  # Direct manager
Required: True
```

**Step 2: Department Head**

```python
Sequence: 2
Level: 2
Approver Type: manager_employee_id.manager_employee_id  # Manager's manager
Required: True
```

**Step 3: Director**

```python
Sequence: 3
Level: 3
Approver Type: specific_user
Specific User: [Select Director]
Required: True
```

### 4. Security Groups

Assign users ke groups yang sesuai:

**Path**: `Settings → Users & Companies → Users → Edit User → Access Rights`

- **Approval Manager**: Full access untuk konfigurasi approval
- **Approval User**: Basic access untuk submit dan approve

---

## 🚀 Usage

### For End Users

#### Submitting Document for Approval

1. Create document (e.g., Purchase Order)
2. Click **"Request Approval"** button
3. System akan:
   - Create approval request
   - Assign ke approver pertama
   - Send notification

#### Approving Document

1. Open notification atau To-Do activity
2. Review document
3. Click **"Approve"** button
4. Document akan move ke next approver atau selesai

#### Rejecting Document

1. Open document yang pending approval
2. Click **"Reject"** button
3. Enter rejection reason
4. Document akan kembali ke requester

### For Administrators

#### Monitoring Approvals

**Path**: `Approvals → Approval Requests`

Filter options:

- My Pending Approvals
- All Pending
- Approved
- Rejected

#### Audit Trail

Check approval history:

```
Open Approval Request → History tab
```

---

## 🔧 Integration Guide

### Integrate New Model with Approval Engine

#### Step 1: Inherit Mixin

```python
from odoo import models, fields

class YourModel(models.Model):
    _name = 'your.model'
    _inherit = ['your.model', 'approval.mixin']

    # Your model fields here
```

#### Step 2: Add UI Elements

Add buttons dan status field ke form view:

```xml
<header>
    <button name="action_request_approval"
            type="object"
            string="Request Approval"
            invisible="approval_state != 'draft'"
            class="btn-primary"/>

    <button name="action_approve_step"
            type="object"
            string="Approve"
            invisible="not is_approver"
            class="btn-success"/>

    <button name="action_reject_step"
            type="object"
            string="Reject"
            invisible="not is_approver"
            class="btn-danger"/>

    <field name="approval_state" widget="statusbar"/>
</header>

<sheet>
    <!-- Add approval_request_id as invisible field -->
    <field name="approval_request_id" invisible="1"/>
    <field name="is_approver" invisible="1"/>

    <!-- Your form content -->
</sheet>
```

#### Step 3: Implement Final Method

Method yang akan dipanggil setelah semua approval selesai:

```python
def action_confirm(self):
    """Method called after all approvals are done"""
    self.ensure_one()
    # Your business logic here
    self.write({'state': 'confirmed'})
    return True
```

#### Step 4: Configure via UI

1. Create Approval Category untuk model anda
2. Create Approval Configuration dengan routing rules
3. Define approval steps

---

## 🔒 Security

### Security Groups

| Group            | XML ID                   | Description                  |
| ---------------- | ------------------------ | ---------------------------- |
| Approval Manager | `group_approval_manager` | Full access to configuration |
| Approval User    | `group_approval_user`    | Basic approval rights        |

### Record Rules

1. **Manager Full Access**: Manager can see all approval requests
2. **User Own Records**: User can only see requests they created or need to approve
3. **Approver Access**: Current approver can see pending requests assigned to them

### Anti-Bypass Protection

Module memiliki built-in protection untuk mencegah bypass approval:

- Context flag validation pada create/write
- Requester auto-set ke current user (kecuali manager)
- Config validation untuk prevent invalid routing
- State transition guards

---

## 📚 API Reference

### approval.mixin Methods

#### `action_request_approval()`

Submit document untuk approval.

**Returns**: `None`

**Raises**:

- `ValidationError`: Jika tidak ada config yang match

**Example**:

```python
record.action_request_approval()
```

#### `action_approve_step()`

Approve current step.

**Returns**: `None`

**Side Effects**:

- Process next step
- Update approval_state jika selesai
- Call final_method jika semua step approved

#### `action_reject_step()`

Reject approval request (via wizard).

**Returns**: `dict` (wizard action)

#### `_get_approval_config()`

Find matching approval configuration.

**Returns**: `approval.config` record atau `False`

### approval.request Methods

#### `process_approval_step(user, action, notes='')`

Process approval atau rejection.

**Parameters**:

- `user` (res.users): User yang melakukan action
- `action` (str): 'approve' atau 'reject'
- `notes` (str): Optional notes

**Returns**: `bool` - True jika workflow selesai

#### `get_current_approver_user()`

Get approver untuk current step.

**Returns**: `res.users` record atau `False`

### approval.config Methods

#### `find_for_record(record)`

Find configuration yang match untuk record.

**Parameters**:

- `record` (Model): Record yang akan di-check

**Returns**: `approval.config` record pertama yang match

**Algorithm**:

1. Filter config by active & model
2. Evaluate domain_condition untuk setiap config
3. Return first match (ordered by ID)

---

## 📁 Project Structure

```
dynamic_approval_engine/
├── __init__.py                          # Module initializer
├── __manifest__.py                      # Module metadata & dependencies
├── docker-compose.yaml                  # Docker setup (optional)
├── README.md                            # This file
│
├── config/                              # Configuration files
│   └── odoo.conf                        # Odoo configuration
│
├── models/                              # Core business logic
│   ├── __init__.py
│   ├── approval_category.py             # Category model (model mapping)
│   ├── approval_config.py               # Configuration model (routing rules)
│   ├── approval_config_line.py          # Configuration lines (steps)
│   ├── approval_request.py              # Main workflow engine
│   ├── approval_history.py              # Audit trail
│   └── approval_mixin.py                # Abstract mixin untuk integration
│
├── security/                            # Access control
│   ├── security.xml                     # Security groups
│   ├── ir.model.access.csv              # Model access rights
│   └── approval_rules.xml               # Record rules
│
├── views/                               # User interface
│   ├── menus.xml                        # Menu structure
│   ├── approval_category_views.xml      # Category views
│   ├── approval_config_views.xml        # Configuration views
│   └── approval_request_views.xml       # Request views & filters
│
└── wizards/                             # Transient models
    ├── __init__.py
    ├── approval_rejection_wizard.py     # Rejection reason wizard
    └── approval_rejection_wizard_views.xml
```

### Key Files Description

| File                      | Purpose                                              |
| ------------------------- | ---------------------------------------------------- |
| `approval_mixin.py`       | Abstract model untuk di-inherit oleh business models |
| `approval_request.py`     | Core workflow engine, manages approval lifecycle     |
| `approval_config.py`      | Routing rules & domain evaluation                    |
| `approval_config_line.py` | Individual approval steps & approver resolution      |
| `approval_history.py`     | Audit trail untuk compliance                         |
| `approval_category.py`    | Model-to-approval mapping                            |

---

## 💻 Development

### Setup Development Environment

```bash
# Clone Odoo 18
git clone https://github.com/odoo/odoo.git --depth 1 --branch 18.0

# Navigate to custom addons
cd odoo/addons/custom

# Module sudah ada di: dynamic_approval_engine/

# Install dependencies
pip install -r odoo/requirements.txt

# Run Odoo with dev mode
./odoo-bin --addons-path=addons,addons/custom \
           --dev=all \
           -d your_database \
           -i dynamic_approval_engine
```

### Development Guidelines

1. **Follow Odoo Coding Guidelines**: [Odoo Coding Guidelines](https://www.odoo.com/documentation/18.0/contributing/development/coding_guidelines.html)

2. **Model Naming Convention**:
   - Models: `approval.*`
   - Abstract models: `approval.mixin`

3. **Security First**:
   - Always validate user permissions
   - Use `ensure_one()` untuk single record operations
   - Validate domain conditions untuk prevent injection

4. **Testing**:
   - Test domain evaluation dengan berbagai conditions
   - Test approval flow untuk multi-step scenarios
   - Test security rules untuk different user roles

### Extending the Module

#### Add Custom Approver Type

Edit `approval_config_line.py`:

```python
approver_type = fields.Selection([
    ('specific_user', 'Specific User'),
    ('manager_employee_id', 'Direct Manager'),
    # Add your custom type
    ('department_head', 'Department Head'),
], default='specific_user')

def _resolve_approver(self, source_record):
    # Add your custom logic
    if self.approver_type == 'department_head':
        return source_record.employee_id.department_id.manager_id.user_id
    return super()._resolve_approver(source_record)
```

---

## 🐛 Troubleshooting

### Common Issues

#### 1. "No matching approval configuration"

**Problem**: ValidationError saat request approval

**Solution**:

- Check apakah ada active configuration untuk model tersebut
- Verify domain_condition matches record
- Check field dependencies dalam domain

#### 2. "User cannot approve own request"

**Problem**: Self-approval tidak diizinkan tapi terjadi

**Solution**:

- Check `allow_self_approve` flag di configuration
- Verify approver resolution logic
- Ensure requester_id != approver

#### 3. "Approver not found"

**Problem**: Current approver resolve ke False

**Solution**:

- Check employee_id link untuk source record
- Verify manager_employee_id set di HR
- Check specific_user_id di config line

#### 4. "Permission Denied"

**Problem**: AccessError saat approve/reject

**Solution**:

- Verify user dalam group_approval_user
- Check record rules untuk model
- Verify is_waiting_approver computed correctly

### Debug Mode

Enable developer mode untuk troubleshooting:

```
Settings → Activate Developer Mode
```

Check logs:

```bash
tail -f /var/log/odoo/odoo-server.log | grep approval
```

---

## 🤝 Contributing

Contributions are welcome! Untuk contribute:

1. Fork repository
2. Create feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to branch (`git push origin feature/AmazingFeature`)
5. Open Pull Request

### Development Workflow

1. **Create Issue**: Describe feature/bug
2. **Discuss**: Wait for approval dari maintainer
3. **Implement**: Follow coding guidelines
4. **Test**: Ensure all tests pass
5. **Document**: Update README jika perlu
6. **Submit PR**: Link ke issue

---

## 📄 License

This module is licensed under **LGPL-3** (GNU Lesser General Public License v3.0).

```
Copyright (C) 2026 Your Company

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU Lesser General Public License as
published by the Free Software Foundation, either version 3 of the
License, or (at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
GNU Lesser General Public License for more details.
```

---

## 📞 Support & Contact

- **Documentation**: [Internal Wiki](#)
- **Issue Tracker**: [GitHub Issues](#)
- **Email**: support@yourcompany.com
- **Slack**: #approval-engine

---

## 🗺️ Roadmap

### Version 18.0.2.0.0 (Q2 2026)

- [ ] Parallel approval support
- [ ] Delegation mechanism
- [ ] Mobile app integration
- [ ] Enhanced reporting dashboard

### Version 18.0.3.0.0 (Q3 2026)

- [ ] Multi-company support
- [ ] Approval templates
- [ ] SLA monitoring
- [ ] Integration dengan external systems

---

<div align="center">

**Made with ❤️ by Your Development Team**

[⬆ Back to Top](#dynamic-approval-engine)

</div>
