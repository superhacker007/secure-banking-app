#!/usr/bin/env python3
"""
Script to make a user an admin
"""
import os
from app import create_app, db
from app.models.user import User

# Create app context
app = create_app()
with app.app_context():
    # Find the admin user
    admin_user = User.query.filter_by(email='admin@banking.com').first()
    
    if admin_user:
        # Set admin role and verify the user
        admin_user.role = 'admin'
        admin_user.is_verified = True
        admin_user.kyc_status = 'approved'
        
        # Save changes
        db.session.commit()
        
        print(f"✅ User {admin_user.email} is now an admin!")
        print(f"   - Role: {admin_user.role}")
        print(f"   - Verified: {admin_user.is_verified}")
        print(f"   - KYC Status: {admin_user.kyc_status}")
    else:
        print("❌ Admin user not found! Please register admin@banking.com first.")