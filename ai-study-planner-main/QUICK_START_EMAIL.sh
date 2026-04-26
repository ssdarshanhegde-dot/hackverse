#!/bin/bash
# QUICK START COMMANDS FOR EMAIL SYSTEM

# =============================================================================
# STEP 1: START NODE.JS BACKEND
# =============================================================================
echo "🚀 Starting Node.js Email Backend..."
cd node_backend
npm install  # First time only
npm start
# Expected output:
# ✅ Email transporter is ready to send emails
# ✅ Server running on port 5000

# =============================================================================
# STEP 2: TEST EMAIL SYSTEM (in another terminal)
# =============================================================================
echo "🧪 Testing Email System..."
python test_email_system.py
# This will:
# - Check if backend is running
# - Send a test email
# - Show verification instructions

# =============================================================================
# STEP 3: VERIFY IN GMAIL
# =============================================================================
echo "📧 Check Gmail inbox for:"
echo "   From: jananivenkatesh68@gmail.com"
echo "   Subject: 🚨 Student Performance Alert"
echo "   Should arrive within 5 seconds"
echo ""
echo "If not in Inbox, check:"
echo "   - Spam folder"
echo "   - Promotions tab"
echo "   - All Mail"

# =============================================================================
# STEP 4: MANUAL EMAIL TEST (optional)
# =============================================================================
# Using cURL:
curl -X POST http://localhost:5000/send-email \
  -H "Content-Type: application/json" \
  -d '{
    "student_name": "Test Student",
    "parent_email": "jananivenkatesh68@gmail.com",
    "subject": "Mathematics",
    "score": 75,
    "status": "Not Completed",
    "message": "This is a test email"
  }'

# Using Python:
python -c "
import requests
requests.post('http://localhost:5000/send-email', json={
    'student_name': 'Test Student',
    'parent_email': 'jananivenkatesh68@gmail.com',
    'subject': 'Mathematics',
    'score': 75,
    'status': 'Not Completed'
})
print('✅ Email sent')
"

# =============================================================================
# TROUBLESHOOTING COMMANDS
# =============================================================================

# Check if Node backend is running
curl http://localhost:5000/health

# View Node backend logs in real-time
npm start 2>&1 | grep "Email\|Error\|success"

# Test email connectivity
python -c "import socket; socket.create_connection(('gmail.com', 587), timeout=5)"

# Verify .env file exists and has credentials
cat node_backend/.env

# =============================================================================
# COMMON ISSUES & QUICK FIXES
# =============================================================================

# Issue: Cannot connect to Node backend
# Fix: Make sure Node is running: npm start

# Issue: Email not arriving
# Fix: Check .env file has correct App Password (not regular Gmail password)

# Issue: "Invalid login" error
# Fix: Regenerate App Password at: https://myaccount.google.com/apppasswords

# Issue: Emails in Spam
# Fix: Mark as "Not Spam" in Gmail to improve delivery next time

# =============================================================================
# RUNNING STREAMLIT APP
# =============================================================================

# Make sure Node backend is running first, then:
cd ai-study-planner-main
streamlit run app.py

# When you generate student alerts, emails should be sent
# Check Node terminal for logs!

# =============================================================================
# MONITOR REAL-TIME LOGS
# =============================================================================

# In Node terminal, you'll see:
# 📩 Email API called at: 2026-04-04T10:30:45.123Z
# 📧 Target Email: parent@gmail.com
# 👤 Student: John Doe
# 📚 Subject: Mathematics
# ⏳ Sending email...
# ✅ Email sent successfully!
# 📮 Message ID: abc123@mail.gmail.com

# =============================================================================
# QUICK VALIDATION
# =============================================================================

# All of these should work:
echo "✅ 1. Test health check"
curl http://localhost:5000/health

echo "✅ 2. Test email endpoint"
python test_email_system.py

echo "✅ 3. Check Gmail inbox"
echo "   Open: https://mail.google.com"

echo "✅ 4. Verify Streamlit integration"
echo "   Run: streamlit run app.py"

# =============================================================================
# SUCCESS INDICATORS
# =============================================================================

# Node Terminal Should Show:
# ✅ Environment Check: SMTP_USER and SMTP_PASSWORD set
# ✅ Email transporter is ready to send emails
# ✅ Server running on port 5000
# ✅ Email sent successfully!
# ✅ Message ID logged

# Gmail Inbox Should Have:
# ✅ Email from jananivenkatesh68@gmail.com
# ✅ Subject with 🚨 emoji
# ✅ Student name and details
# ✅ Received within 5 seconds

# =============================================================================
# FINAL CHECKLIST
# =============================================================================

# [ ] Node backend installed (npm install)
# [ ] Node backend running (npm start)
# [ ] .env file has correct Gmail credentials
# [ ] test_email_system.py runs without errors
# [ ] Emails appear in Gmail inbox within 5 seconds
# [ ] Node logs show "✅ Email sent successfully!"
# [ ] Streamlit app sends emails correctly
# [ ] No emails in spam folder
# [ ] Email content is properly formatted

echo "🎉 All set! Your email system is ready!"
