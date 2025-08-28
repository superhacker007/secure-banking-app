#!/usr/bin/env python3
"""
Test script to verify customer transfer functionality
This script simulates the complete customer transfer workflow:
1. Customer login
2. Fetch customer accounts
3. Account lookup (both by number and phone)
4. Transfer initiation
"""

import requests
import json
import sys

BASE_URL = "http://localhost:8080"

class CustomerTransferTester:
    def __init__(self):
        self.session = requests.Session()
        self.token = None
        self.customer_accounts = []
        
    def login(self, email, password):
        """Test customer login"""
        print(f"🔐 Testing login for customer: {email}")
        
        response = self.session.post(f"{BASE_URL}/api/auth/login", 
                                   json={
                                       "identifier": email,
                                       "password": password
                                   })
        
        if response.status_code == 200:
            data = response.json()
            self.token = data['access_token']
            print(f"✅ Login successful! User: {data['user']['first_name']} {data['user']['last_name']}")
            print(f"   Role: {data['user']['role']}")
            print(f"   Email: {data['user']['email']}")
            
            # Set auth header
            self.session.headers.update({
                'Authorization': f'Bearer {self.token}'
            })
            return True
        else:
            print(f"❌ Login failed: {response.text}")
            return False
    
    def fetch_accounts(self):
        """Fetch customer's accounts"""
        print("\n💳 Fetching customer accounts...")
        
        response = self.session.get(f"{BASE_URL}/api/accounts")
        
        if response.status_code == 200:
            data = response.json()
            self.customer_accounts = data.get('accounts', [])
            
            print(f"✅ Found {len(self.customer_accounts)} account(s):")
            for account in self.customer_accounts:
                print(f"   Account: {account['account_number']}")
                print(f"   Name: {account['account_name']}")
                print(f"   Balance: GHS {account['balance']}")
                print(f"   Available: GHS {account['available_balance']}")
                print()
            return True
        else:
            print(f"❌ Failed to fetch accounts: {response.text}")
            return False
    
    def test_account_lookup(self, search_value, search_type):
        """Test account lookup functionality"""
        print(f"\n🔍 Testing account lookup: {search_type} = {search_value}")
        
        response = self.session.post(f"{BASE_URL}/api/transactions/lookup-account",
                                   json={
                                       "search_value": search_value,
                                       "search_type": search_type
                                   })
        
        if response.status_code == 200:
            data = response.json()
            account = data['account']
            print(f"✅ Account found!")
            print(f"   Account Number: {account['account_number']}")
            print(f"   Account Name: {account['account_name']}")
            print(f"   Owner: {account['owner']['full_name']}")
            print(f"   Phone: {account['owner']['phone']}")
            print(f"   Email: {account['owner']['email']}")
            return account
        else:
            print(f"❌ Account lookup failed: {response.text}")
            return None
    
    def test_transfer(self, from_account_id, to_account_number, amount, description):
        """Test money transfer"""
        print(f"\n💸 Testing transfer: GHS {amount}")
        print(f"   From Account ID: {from_account_id}")
        print(f"   To Account: {to_account_number}")
        print(f"   Description: {description}")
        
        response = self.session.post(f"{BASE_URL}/api/transactions/transfer",
                                   json={
                                       "from_account_id": from_account_id,
                                       "to_account_number": to_account_number,
                                       "amount": amount,
                                       "description": description,
                                       "notes": description
                                   })
        
        print(f"   Response Status: {response.status_code}")
        print(f"   Response Body: {response.text}")
        
        if response.status_code in [200, 201]:
            data = response.json()
            if data.get('message') == 'Transfer completed successfully':
                print(f"✅ Transfer successful!")
                print(f"   Transaction ID: {data['transaction']['id']}")
                print(f"   Reference: {data['transaction']['reference_number']}")
                print(f"   Amount: GHS {data['transaction']['amount']}")
                print(f"   Fee: GHS {data['transaction']['fee']}")
                print(f"   New Balance: GHS {data['from_account']['new_balance']}")
                return True
            else:
                print(f"❌ Transfer failed: {data.get('message', 'Unknown error')}")
                return False
        else:
            print(f"❌ Transfer failed with status {response.status_code}: {response.text}")
            return False

def main():
    tester = CustomerTransferTester()
    
    print("🏦 Customer Money Transfer Test Suite")
    print("=" * 50)
    
    # Test 1: Customer Login
    if not tester.login("john@example.com", "SecurePass123!"):
        print("❌ Test suite failed: Cannot login")
        return
    
    # Test 2: Fetch Customer Accounts
    if not tester.fetch_accounts():
        print("❌ Test suite failed: Cannot fetch accounts")
        return
    
    if not tester.customer_accounts:
        print("❌ Test suite failed: No accounts found")
        return
    
    sender_account = tester.customer_accounts[0]
    
    # Test 3: Account Lookup by Account Number
    recipient_account = tester.test_account_lookup("1780182964", "account_number")
    if not recipient_account:
        print("❌ Account lookup by account number failed")
        return
    
    # Test 4: Account Lookup by Phone Number  
    phone_account = tester.test_account_lookup("0548075570", "phone")
    if not phone_account:
        print("❌ Account lookup by phone number failed")
        return
    
    # Test 5: Small Transfer Test (using phone lookup result)
    print(f"\n📋 Transfer Summary:")
    print(f"   From: {sender_account['account_name']} ({sender_account['account_number']})")
    print(f"   To: {phone_account['owner']['full_name']} ({phone_account['account_number']})")
    print(f"   Amount: GHS 10.00")
    
    if sender_account['available_balance'] >= 12.00:  # 10 + 2 fee
        transfer_success = tester.test_transfer(
            from_account_id=sender_account['id'],
            to_account_number=phone_account['account_number'], 
            amount=10.00,
            description="Test transfer from customer interface"
        )
        
        if transfer_success:
            print("\n🎉 All tests completed successfully!")
            print("✅ Customer login works")
            print("✅ Account fetching works") 
            print("✅ Account lookup by number works")
            print("✅ Account lookup by phone works")
            print("✅ Money transfer works")
        else:
            print("\n❌ Transfer test failed")
    else:
        print(f"\n⚠️  Insufficient balance for transfer test")
        print(f"   Available: GHS {sender_account['available_balance']}")
        print(f"   Required: GHS 12.00 (10.00 + 2.00 fee)")
        print("\n🎉 Lookup tests completed successfully!")
        print("✅ Customer login works")
        print("✅ Account fetching works") 
        print("✅ Account lookup by number works")
        print("✅ Account lookup by phone works")

if __name__ == "__main__":
    main()