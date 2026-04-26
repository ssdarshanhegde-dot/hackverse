"""
Test Email System - Verify Gmail delivery
Run this after starting Node.js backend
"""
import requests
import time
import json

# Configuration
NODE_BACKEND_URL = "http://localhost:5000"
TEST_PARENT_EMAIL = "jananivenkatesh68@gmail.com"  # Change this to your email

def test_health_check():
    """Test if Node backend is running"""
    print("\n" + "="*60)
    print("1️⃣  HEALTH CHECK")
    print("="*60)
    
    try:
        response = requests.get(f"{NODE_BACKEND_URL}/health", timeout=5)
        if response.status_code == 200:
            print("✅ Backend is running")
            print(f"Response: {response.json()}")
            return True
        else:
            print("❌ Backend returned error")
            return False
    except requests.exceptions.ConnectionError:
        print(f"❌ Cannot connect to {NODE_BACKEND_URL}")
        print("   Make sure Node backend is running: npm start")
        return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_send_actual_email():
    """Send a real email to test delivery"""
    print("\n" + "="*60)
    print("2️⃣  SEND ACTUAL EMAIL TEST")
    print("="*60)
    
    payload = {
        "student_name": "Test Student",
        "parent_email": TEST_PARENT_EMAIL,
        "subject": "Mathematics",
        "score": 65,
        "status": "Not Completed",
        "message": "This is a test email to verify Gmail delivery system."
    }
    
    print(f"\n📧 Sending email to: {TEST_PARENT_EMAIL}")
    print(f"👤 Student: {payload['student_name']}")
    print(f"📚 Subject: {payload['subject']}")
    print(f"📊 Score: {payload['score']}")
    
    try:
        response = requests.post(
            f"{NODE_BACKEND_URL}/send-email",
            json=payload,
            timeout=10
        )
        
        print(f"\nStatus Code: {response.status_code}")
        result = response.json()
        
        if response.status_code == 200 and result.get("success"):
            print("✅ Email sent successfully!")
            print(f"📮 Message ID: {result.get('messageId', 'N/A')}")
            print(f"⏱️  Timestamp: {result.get('timestamp', 'N/A')}")
            return True
        else:
            print("❌ Email sending failed")
            print(f"Message: {result.get('message', 'Unknown error')}")
            if "error" in result:
                print(f"Details: {result['error']}")
            return False
    except requests.exceptions.Timeout:
        print("❌ Request timeout - Backend took too long to respond")
        return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_test_email():
    """Send a simple test email"""
    print("\n" + "="*60)
    print("3️⃣  SEND TEST EMAIL")
    print("="*60)
    
    payload = {
        "email": TEST_PARENT_EMAIL
    }
    
    print(f"\n🧪 Sending test email to: {TEST_PARENT_EMAIL}")
    
    try:
        response = requests.post(
            f"{NODE_BACKEND_URL}/test-email",
            json=payload,
            timeout=10
        )
        
        print(f"Status Code: {response.status_code}")
        result = response.json()
        
        if response.status_code == 200 and result.get("success"):
            print("✅ Test email sent successfully!")
            print(f"📮 Message ID: {result.get('messageId', 'N/A')}")
            return True
        else:
            print("❌ Test email failed")
            print(f"Message: {result.get('message', 'Unknown error')}")
            return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def check_gmail_tips():
    """Show tips for checking Gmail"""
    print("\n" + "="*60)
    print("📬 GMAIL VERIFICATION INSTRUCTIONS")
    print("="*60)
    print("""
After sending emails, check your Gmail inbox:

1. ✅ CHECK INBOX
   - Log in to Gmail: https://mail.google.com
   - Look for emails from: jananivenkatesh68@gmail.com
   - Subject: "🚨 Student Performance Alert" or "🧪 Test Email"

2. 📬 CHECK SPAM FOLDER
   - If not in Inbox, check Spam folder
   - Mark as "Not Spam" to improve delivery

3. 📬 CHECK PROMOTIONS TAB
   - Sometimes emails arrive in Promotions tab
   - Drag to Primary folder

4. 🔍 CHECK EMAIL DETAILS
   - Click email to see:
     - Sent timestamp
     - Message ID
     - Sender information

5. ⏱️ TIMING
   - Emails should arrive within 1-5 seconds
   - If delayed, check Node terminal for errors

6. 📋 NODE TERMINAL LOGS
   - Look for messages like:
     ✅ "✅ Email sent successfully!"
     📮 "📮 Message ID: <id>"
     ❌ Any error messages
""")

def main():
    print("\n" + "="*60)
    print("🚀 AI STUDY PLANNER - EMAIL SYSTEM TEST")
    print("="*60)
    print(f"Backend URL: {NODE_BACKEND_URL}")
    print(f"Test Email: {TEST_PARENT_EMAIL}")
    
    # Run tests
    if not test_health_check():
        print("\n💡 Make sure Node backend is running:")
        print("   cd node_backend")
        print("   npm start")
        return
    
    time.sleep(1)
    
    # Test actual email
    email_success = test_send_actual_email()
    
    time.sleep(2)
    
    # Test simple email
    test_success = test_test_email()
    
    # Show results
    print("\n" + "="*60)
    print("📊 TEST RESULTS")
    print("="*60)
    print(f"Health Check: ✅")
    print(f"Send Email: {'✅' if email_success else '❌'}")
    print(f"Test Email: {'✅' if test_success else '❌'}")
    
    check_gmail_tips()
    
    print("\n" + "="*60)
    print("✨ Testing Complete!")
    print("="*60)
    print("\n👉 Next Steps:")
    print("   1. Check Gmail inbox for received emails")
    print("   2. Verify emails appear in Inbox (not Spam)")
    print("   3. Review Node terminal for detailed logs")
    print("   4. Check message IDs and timestamps\n")

if __name__ == "__main__":
    main()
