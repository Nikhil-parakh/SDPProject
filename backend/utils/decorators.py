from functools import wraps
from flask import jsonify
from flask_jwt_extended import verify_jwt_in_request, get_jwt

def role_required(allowed_roles):
    """
    Decorator to restrict access based on user roles.
    allowed_roles: list of strings (e.g., ['Admin', 'Company Manager'])
    """
    def wrapper(fn):
        @wraps(fn)
        def decorator(*args, **kwargs):
            verify_jwt_in_request()

            claims = get_jwt()              # ✅ correct source
            user_role = claims.get('role') # ✅ role comes from claims

            if user_role not in allowed_roles:
                return jsonify({
                    "error": "Access forbidden: Insufficient permissions"
                }), 403

            return fn(*args, **kwargs)
        return decorator
    return wrapper


def admin_required(fn):
    return role_required(['Admin'])(fn)
