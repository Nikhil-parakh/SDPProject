from flask import Blueprint, jsonify, request
from extensions import db
from models import Company, User, SalesData
from utils.decorators import admin_required

# =====================================================================================
# Blueprint (ACTUAL API ROUTES)
# =====================================================================================
admin_bp = Blueprint('admin', __name__, url_prefix='/admin')

# =====================================================================================
# ADMIN DASHBOARD
# =====================================================================================

@admin_bp.route('/dashboard', methods=['GET'])
@admin_required
def dashboard():
    """
    Admin dashboard API
    Returns platform level statistics
    """
    companies = Company.query.all()
    total_users = User.query.count()
    total_sales_records = SalesData.query.count()
    
    return jsonify({
        "stats": {
            "total_companies": len(companies),
            "total_users": total_users,
            "total_sales_records": total_sales_records
        },
        "companies": [c.to_dict() for c in companies]
    }), 200


# =====================================================================================
# CREATE COMPANY (ADMIN)
# =====================================================================================

@admin_bp.route('/company', methods=['POST'])
@admin_required
def create_company():
    """
    Admin creates a company directly
    """
    data = request.get_json()
    name = data.get('name')
    
    if Company.query.filter_by(name=name).first():
        return jsonify({"error": "Company already exists"}), 400
        
    new_company = Company(name=name)
    db.session.add(new_company)
    db.session.commit()
    
    return jsonify({
        "message": "Company created",
        "company": new_company.to_dict()
    }), 201
