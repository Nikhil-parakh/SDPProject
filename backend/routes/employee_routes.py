from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt
from werkzeug.utils import secure_filename
import os
import uuid
import pandas as pd

from extensions import db
from models import UploadedFile, ColumnMapping
from utils.validators import allowed_file
from utils.decorators import role_required

from services.data_cleaning_service import clean_and_store_sales_data
from utils.column_mapping import auto_map_optional_columns

employee_bp = Blueprint("employee", __name__, url_prefix="/employee")


# ==========================================================
# CONFIG – REQUIRED & OPTIONAL LOGICAL COLUMNS
# ==========================================================

REQUIRED_LOGICAL_COLUMNS = [
    "order_id",
    "order_date",
    "product_id",
    "quantity",
    "unit_price",
    "payment_mode"
]

OPTIONAL_LOGICAL_COLUMNS = [
    "product_name",
    "category",
    "sales_channel",
    "state",
    "city"
]


# ==========================================================
# PHASE 1️⃣ – UPLOAD & DETECT COLUMNS
# ==========================================================
@employee_bp.route("/upload", methods=["POST"])
@jwt_required()
@role_required(["Employee"])
def upload_file():

    if "file" not in request.files:
        return jsonify({"error": "File is required"}), 400

    file = request.files["file"]

    if file.filename == "":
        return jsonify({"error": "No file selected"}), 400

    if not allowed_file(file.filename):
        return jsonify({"error": "Only CSV allowed"}), 400

    claims = get_jwt()
    user_id = claims.get("user_id")
    company_id = claims.get("company_id")

    if not company_id:
        return jsonify({"error": "Employee not linked to company"}), 400

    # ---------------------------
    # Save file
    # ---------------------------
    original_filename = secure_filename(file.filename)
    ext = original_filename.rsplit(".", 1)[1].lower()

    unique_filename = f"{uuid.uuid4().hex}_{original_filename}"

    base_upload_dir = current_app.config.get("UPLOAD_FOLDER", "uploads")

    upload_dir = os.path.join(base_upload_dir, "raw_files")
    os.makedirs(upload_dir, exist_ok=True)

    file_path = os.path.join(upload_dir, unique_filename)
    file.save(file_path)

    uploaded_file = UploadedFile(
        filename=original_filename,
        file_path=file_path,
        file_type=ext,
        uploaded_by=user_id,
        company_id=company_id
    )

    db.session.add(uploaded_file)
    db.session.commit()

    # ---------------------------
    # Detect CSV headers
    # ---------------------------
    try:
        df = pd.read_csv(file_path, nrows=0)
        detected_columns = list(df.columns)
    except Exception as e:
        return jsonify({
            "error": "Failed to read CSV",
            "details": str(e)
        }), 400

    # ======================================================
    # 🔥 CHECK IF MAPPING EXISTS FOR COMPANY
    # ======================================================

    saved_mapping_obj = ColumnMapping.query.filter_by(
        company_id=company_id
    ).first()

    if saved_mapping_obj:
        saved_mapping = saved_mapping_obj.mapping_json

        # Check if all required actual columns exist in this file
        if all(
            actual_col in detected_columns
            for actual_col in saved_mapping.values()
        ):
            # 🔥 Auto apply mapping
            result, status = clean_and_store_sales_data(
                file_path=file_path,
                company_id=company_id,
                uploaded_file_id=uploaded_file.id,
                column_mapping=saved_mapping
            )

            if status == 201:
                return jsonify({
                    "message": "File auto-processed using saved mapping",
                    "cleaning_report": result
                }), 201

    # ======================================================
    # If no mapping OR structure mismatch → ask user
    # ======================================================

    system_optional_mapping = auto_map_optional_columns(
        detected_columns=detected_columns,
        optional_columns=OPTIONAL_LOGICAL_COLUMNS
    )

    return jsonify({
        "message": "Column mapping required",
        "uploaded_file_id": uploaded_file.id,
        "detected_columns": detected_columns,
        "required_columns": REQUIRED_LOGICAL_COLUMNS,
        "optional_columns": OPTIONAL_LOGICAL_COLUMNS,
        "system_optional_mapping": system_optional_mapping
    }), 200


# ==========================================================
# PHASE 2️⃣ – USER MAPPING + CLEANING + SAVE TEMPLATE
# ==========================================================
@employee_bp.route("/map-columns", methods=["POST"])
@jwt_required()
@role_required(["Employee"])
def map_columns_and_process():

    data = request.get_json()

    uploaded_file_id = data.get("uploaded_file_id")
    required_mapping = data.get("required_mapping")
    optional_mapping = data.get("optional_mapping", {})
    system_optional_mapping = data.get("system_optional_mapping", {})

    if not uploaded_file_id or not required_mapping:
        return jsonify({
            "error": "uploaded_file_id and required_mapping are mandatory"
        }), 400

    uploaded_file = UploadedFile.query.get(uploaded_file_id)

    if not uploaded_file:
        return jsonify({"error": "Uploaded file not found"}), 404

    if uploaded_file.file_type != "csv":
        return jsonify({"error": "Column mapping only allowed for CSV"}), 400

    # ---------------------------
    # Validate required mapping
    # ---------------------------
    missing_required = [
        col for col in REQUIRED_LOGICAL_COLUMNS
        if col not in required_mapping or not required_mapping[col]
    ]

    if missing_required:
        return jsonify({
            "error": "Required columns must be mapped by user",
            "missing_required_columns": missing_required
        }), 400

    # ---------------------------
    # Merge final mapping
    # ---------------------------
    final_column_mapping = {
        **system_optional_mapping,
        **optional_mapping,
        **required_mapping
    }

    claims = get_jwt()
    company_id = claims.get("company_id")

    # ---------------------------
    # Clean & Store Data
    # ---------------------------
    result, status = clean_and_store_sales_data(
        file_path=uploaded_file.file_path,
        company_id=company_id,
        uploaded_file_id=uploaded_file.id,
        column_mapping=final_column_mapping
    )

    if status != 201:
        return jsonify({
            "message": "CSV uploaded but cleaning failed",
            "error": result
        }), status

    # ======================================================
    # 🔥 SAVE OR UPDATE COLUMN MAPPING TEMPLATE
    # ======================================================

    existing_mapping = ColumnMapping.query.filter_by(
        company_id=company_id
    ).first()

    if existing_mapping:
        existing_mapping.mapping_json = final_column_mapping
    else:
        new_mapping = ColumnMapping(
            company_id=company_id,
            mapping_json=final_column_mapping
        )
        db.session.add(new_mapping)

    db.session.commit()

    return jsonify({
        "message": "CSV cleaned, stored & mapping saved successfully",
        "cleaning_report": result
    }), 201
