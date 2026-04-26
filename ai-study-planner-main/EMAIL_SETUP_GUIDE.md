# Email System Setup & Troubleshooting Guide

## ✅ SETUP INSTRUCTIONS

### Step 1: Verify Gmail App Password
1. Go to https://myaccount.google.com/apppasswords
2. You should see a list of your generated app passwords
3. Current credentials in `.env`:
   ```
   SMTP_USER=jananivenkatesh68@gmail.com
   SMTP_PASSWORD=ksyg kjva dcms grun
   ```

### Step 2: Start Node.js Backend
```bash
cd node_backend
npm install
npm start
```

You should see:
```
✅ Email transporter is ready to send emails
🚀 AI Study Planner Email Backend
✅ Server running on port 5000
```

### Step 3: Test Email System
```bash
python test_email_system.py
```

---

## 🚀 QUICK START - Send Test Email

### Option 1: Using Python Test Script
```bash
python test_email_system.py
```

### Option 2: Using cURL
```bash
curl -X POST http://localhost:5000/send-email \
  -H "Content-Type: application/json" \
  -d '{
    "student_name": "Test Student",
    "parent_email": "jananivenkatesh68@gmail.com",
    "subject": "Mathematics",
    "score": 75,
    "status": "Not Completed",
    "message": "Test email message"
  }'
```

### Option 3: Using Python Requests
```python
import requests

response = requests.post("http://localhost:5000/send-email", json={
    "student_name": "Test Student",
    "parent_email": "jananivenkatesh68@gmail.com",
    "subject": "Mathematics",
    "score": 75,
    "status": "Not Completed"
})
print(response.json())
```

---

## 🔍 VERIFY EMAIL DELIVERY

### Check Node Terminal Logs
When email is sent successfully, you should see:
```
📩 Email API called at: 2026-04-04T10:30:45.123Z
📧 Target Email: jananivenkatesh68@gmail.com
👤 Student: Test Student
📚 Subject: Mathematics
📊 Score: 75
📌 Status: Not Completed
⏳ Sending email...
✅ Email sent successfully!
📮 Message ID: <message-id>
📬 Response: 250 2.0.0 OK ...
```

### Check Gmail Inbox
1. Go to https://mail.google.com
2. Look for emails from: `jananivenkatesh68@gmail.com`
3. Subject should start with: `🚨 Student Performance Alert`
4. **Email should arrive within 1-5 seconds**

### If Email Not in Inbox
- **Check Spam folder** - Mark as "Not Spam"
- **Check Promotions tab** - Drag to Primary
- **Check All Mail** - Advanced search
- **Check multiple times** - Might take 1-2 minutes first time

---

## ❌ TROUBLESHOOTING

### Issue 1: "Email transporter connection failed"

**Cause**: Gmail credentials are wrong

**Solution**:
1. Go to https://myaccount.google.com/apppasswords
2. Regenerate App Password
3. Update `.env` file:
   ```
   SMTP_PASSWORD=your_new_16_digit_password
   ```
4. Restart Node backend: `npm start`

---

### Issue 2: "Invalid login - Please log in via your web browser"

**Cause**: Using regular Gmail password instead of App Password

**Solution**:
1. STOP using your Gmail account password
2. Go to https://myaccount.google.com/apppasswords
3. Generate a new App Password (16 characters)
4. Use ONLY this 16-character password in `.env`

---

### Issue 3: "less secure app access turned off"

**Cause**: Gmail blocked the connection

**Solution**:
1. Sign in to https://myaccount.google.com
2. Go to Security settings
3. Enable "Less secure app access" OR use App Password (recommended)
4. Go to https://myaccount.google.com/apppasswords to generate App Password

---

### Issue 4: Email Rejected or in Spam

**Cause**: Email content triggers spam filters

**Solution**:
1. Check email subject and content (avoid ALL CAPS, multiple !!!)
2. Use professional email template
3. Don't include suspicious links
4. Whitelist sender in Gmail

---

### Issue 5: "ENOTFOUND - DNS lookup failed"

**Cause**: Network connectivity issue

**Solution**:
1. Check internet connection
2. Verify Gmail isn't blocked by firewall
3. Try using VPN if in restricted network

---

### Issue 6: Timeout Error (30 seconds)

**Cause**: Gmail servers not responding or network issue

**Solution**:
1. Check internet connection
2. Try again - Gmail might be temporarily slow
3. Check Node terminal for errors
4. Restart Node backend

---

## 📋 EMAIL CONTENT VERIFICATION

The improved email template includes:
```
✅ Student Name
✅ Subject/Course
✅ Current Score
✅ Task Status
✅ Professional formatting
✅ Timestamp
✅ Sender identification
```

---

## 🔐 SECURITY CHECKLIST

- ✅ Using App Password (NOT account password)
- ✅ Credentials stored in `.env` (NOT in code)
- ✅ Email validation before sending
- ✅ Proper error handling
- ✅ CORS enabled for cross-origin requests
- ✅ Timeout protection (10 seconds)

---

## 📊 MONITORING & LOGGING

### Node Terminal Shows:
- ✅ When API is called
- ✅ Email target address
- ✅ Student information
- ✅ Success/failure status
- ✅ Message ID (for Gmail reference)
- ✅ Error details if failed

### Streamlit Dashboard Shows:
- ✅ Email sent notification
- ✅ Any error messages
- ✅ Retry suggestions

---

## 🧪 TEST SCENARIOS

### Scenario 1: Basic Email
- Student: John Doe
- Email: your-email@gmail.com
- Subject: Mathematics
- Score: 65
- Status: Not Completed
- Expected: Email in inbox within 5 seconds

### Scenario 2: With Attachment
- Add `report_path` to payload
- Email should include PDF attachment
- Check attachment downloads correctly

### Scenario 3: Low Score Alert
- Score: < 40
- Expected: Email marked with alert emoji
- Parent should receive actionable info

### Scenario 4: Invalid Email
- Email: "invalid.email"
- Expected: 400 error response
- No email sent

---

## ✨ TESTING CHECKLIST

Before considering it working:

- [ ] Node backend starts without errors
- [ ] Health check returns 200
- [ ] Test email sends successfully
- [ ] Email appears in Gmail inbox within 5 seconds
- [ ] Email content is properly formatted
- [ ] Student name appears correctly
- [ ] Score displays correctly
- [ ] Subject line has emoji and alert
- [ ] No emails in Spam folder
- [ ] Message ID shows in Node logs
- [ ] Timestamp is accurate

---

## 📞 NEXT STEPS

1. ✅ Update Node.js code (completed)
2. ✅ Test with test_email_system.py (run now)
3. ✅ Verify emails in Gmail inbox (check now)
4. ✅ Check Node terminal logs (monitor)
5. ✅ Integrate with Streamlit app (next)
6. ✅ Update Streamlit email code to use Node backend (next)

---

## 🎯 SUCCESS CRITERIA

When everything is working:

- ✅ Emails appear in Gmail inbox
- ✅ Emails appear within 5 seconds
- ✅ No errors in Node terminal
- ✅ Message IDs are logged
- ✅ Streamlit shows success messages
- ✅ Email content is professional
- ✅ Attachments (if any) are included
- ✅ No duplicate emails

---

Generated: 2026-04-04
Last Updated: 2026-04-04
