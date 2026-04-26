require("dotenv").config({ path: require("path").join(__dirname, ".env") });

const express = require("express");
const nodemailer = require("nodemailer");
const cors = require("cors");
const bodyParser = require("body-parser");
const fs = require("fs");
const path = require("path");

const app = express();
const PORT = process.env.PORT || 5000;
const monitorSessions = new Map();

app.use(cors());
app.use(bodyParser.json());

// Verify environment variables
console.log("🔍 Environment Check:");
console.log("SMTP_USER:", process.env.SMTP_USER ? "✅ Set" : "❌ Missing");
console.log("SMTP_PASSWORD:", process.env.SMTP_PASSWORD ? "✅ Set" : "❌ Missing");

const transporter = nodemailer.createTransport({
  service: "gmail",
  auth: {
    user: process.env.SMTP_USER || "YOUR_EMAIL_ADDRESS_HERE",
    pass: process.env.SMTP_PASSWORD || "YOUR_EMAIL_PASSWORD_HERE"
  },
});

// Test transporter connection
transporter.verify((error, success) => {
  if (error) {
    console.error("❌ Email transporter connection failed:", error);
  } else {
    console.log("✅ Email transporter is ready to send emails");
  }
});

app.post("/send-email", async (req, res) => {
  console.log("📩 Email API called at:", new Date().toISOString());
  console.log("Request Data:", req.body);

  const {
    student_name,
    parent_email,
    subject,
    score,
    time_spent,
    active_time,
    scheduled_time,
    actual_login_time,
    engagement_score,
    violations,
    status,
    final_status,
    ml_confidence,
    report_path,
    message,
  } = req.body || {};

  // Validation
  if (!student_name || !parent_email || !subject || status === undefined) {
    const missingFields = [];
    if (!student_name) missingFields.push("student_name");
    if (!parent_email) missingFields.push("parent_email");
    if (!subject) missingFields.push("subject");
    if (status === undefined) missingFields.push("status");
    
    console.log("❌ Validation failed. Missing fields:", missingFields.join(", "));
    return res.status(400).json({
      success: false,
      message: `Missing required fields: ${missingFields.join(", ")}`,
    });
  }

  // Validate email format
  const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  if (!emailRegex.test(parent_email)) {
    console.log("❌ Invalid email format:", parent_email);
    return res.status(400).json({
      success: false,
      message: "Invalid email format for parent_email",
    });
  }

  console.log("📧 Target Email:", parent_email);
  console.log("👤 Student:", student_name);
  console.log("📚 Subject:", subject);
  console.log("📊 Score:", score ?? "N/A");
  console.log("🗓️ Scheduled Time:", scheduled_time ?? "N/A");
  console.log("🔐 Actual Login Time:", actual_login_time ?? "N/A");
  console.log("⏱️ Time Spent:", time_spent ?? "N/A");
  console.log("🟢 Active Time:", active_time ?? "N/A");
  console.log("📈 Engagement Score:", engagement_score ?? "N/A");
  console.log("🚫 Violations:", violations ?? "N/A");
  console.log("🎯 ML Confidence:", ml_confidence ?? "N/A");
  console.log("📌 Status:", status);

  // Create professional email body
  const emailBody = `
Dear Parent,

${message ? message + "\n" : ""}

Student Information:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Student Name: ${student_name}
Subject: ${subject}
Scheduled Time: ${scheduled_time ?? "Not Available"}
Actual Login Time: ${actual_login_time ?? "Not Available"}
Current Score: ${score ?? "Not Available"}
Time Spent: ${time_spent ?? "Not Available"} seconds
Active Time: ${active_time ?? "Not Available"} seconds
Engagement Score: ${engagement_score ?? "Not Available"}
Violations: ${violations ?? "Not Available"}
ML Confidence: ${ml_confidence !== undefined ? `${Number(ml_confidence * 100).toFixed(2)}%` : "Not Available"}
Task Status: ${status}
Final Status: ${final_status ?? status}

This is an automated alert from MentorixAI.
Your child's progress is being monitored to ensure optimal learning outcomes.

If you have any questions, please reply to this email.

Best Regards,
AI Study Planner Team
═════════════════════════════════════
System Timestamp: ${new Date().toLocaleString()}
  `.trim();

  const mailOptions = {
    from: process.env.SMTP_USER,
    to: parent_email,
    subject: `🚨 Student Performance Alert - ${student_name}`,
    text: emailBody,
    replyTo: process.env.SMTP_USER,
  };

  // Add attachment if provided
  if (report_path) {
    const resolvedPath = path.resolve(report_path);
    console.log("📎 Attempting to attach file:", resolvedPath);
    
    if (!fs.existsSync(resolvedPath)) {
      console.log("❌ Report attachment not found at:", resolvedPath);
      return res.status(400).json({
        success: false,
        message: `Report attachment not found at path: ${resolvedPath}`,
      });
    }

    mailOptions.attachments = [
      {
        filename: path.basename(resolvedPath),
        path: resolvedPath,
      },
    ];
    console.log("✅ Attachment prepared:", path.basename(resolvedPath));
  }

  try {
    console.log("⏳ Sending email...");
    const info = await transporter.sendMail(mailOptions);
    
    console.log("✅ Email sent successfully!");
    console.log("📮 Message ID:", info.messageId);
    console.log("📬 Response:", info.response);
    console.log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━");
    
    return res.status(200).json({
      success: true,
      message: "Email sent successfully",
      messageId: info.messageId,
      timestamp: new Date().toISOString(),
    });
  } catch (error) {
    console.error("❌ Email Sending Failed!");
    console.error("Error Code:", error.code);
    console.error("Error Message:", error.message);
    console.error("Error Details:", error);
    console.error("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━");
    
    // Provide specific error messages
    let userMessage = `Email failed: ${error.message}`;
    if (error.message.includes("invalid credentials")) {
      userMessage = "Invalid Gmail credentials. Check App Password in .env file";
    } else if (error.message.includes("less secure app")) {
      userMessage = "Gmail blocked the login. Use App Password instead of account password";
    } else if (error.message.includes("Invalid login")) {
      userMessage = "Gmail credentials are invalid. Verify SMTP_USER and SMTP_PASSWORD";
    }
    
    return res.status(500).json({
      success: false,
      message: userMessage,
      error: error.message,
    });
  }
});

app.get("/health", (_req, res) => {
  res.status(200).json({ success: true, message: "Node email backend is running" });
});

app.get("/monitor-state", (req, res) => {
  const sessionId = String(req.query.session_id || "").trim();
  if (!sessionId) {
    return res.status(400).json({ success: false, message: "session_id is required" });
  }

  const state = monitorSessions.get(sessionId) || {
    session_id: sessionId,
    active_time: 0,
    total_time: 0,
    violations: 0,
    is_idle: true,
    last_activity_at: null,
    last_update_at: null,
    visibility_state: "visible",
    last_event: "init",
    last_tab_switch_at: null,
    subject: "",
    student_name: "",
    parent_email: "",
  };

  return res.status(200).json({ success: true, state });
});

app.post("/monitor-event", (req, res) => {
  const payload = req.body || {};
  const sessionId = String(payload.session_id || "").trim();

  if (!sessionId) {
    return res.status(400).json({ success: false, message: "session_id is required" });
  }

  const previous = monitorSessions.get(sessionId) || { session_id: sessionId };
  const state = {
    session_id: sessionId,
    active_time: Number(payload.active_time ?? previous.active_time ?? 0),
    total_time: Number(payload.total_time ?? previous.total_time ?? 0),
    violations: Number(payload.violations ?? previous.violations ?? 0),
    is_idle: Boolean(payload.is_idle ?? previous.is_idle ?? false),
    last_activity_at: payload.last_activity_at ?? previous.last_activity_at ?? null,
    last_update_at: new Date().toISOString(),
    visibility_state: String(payload.visibility_state ?? previous.visibility_state ?? "visible"),
    last_event: String(payload.event_type ?? previous.last_event ?? "heartbeat"),
    last_tab_switch_at: payload.event_type === "tab_switch" ? new Date().toISOString() : (previous.last_tab_switch_at ?? null),
    subject: String(payload.subject ?? previous.subject ?? ""),
    student_name: String(payload.student_name ?? previous.student_name ?? ""),
    parent_email: String(payload.parent_email ?? previous.parent_email ?? ""),
  };

  monitorSessions.set(sessionId, state);
  return res.status(200).json({ success: true, state });
});

app.post("/monitor-reset", (req, res) => {
  const payload = req.body || {};
  const sessionId = String(payload.session_id || "").trim();
  if (!sessionId) {
    return res.status(400).json({ success: false, message: "session_id is required" });
  }

  monitorSessions.set(sessionId, {
    session_id: sessionId,
    active_time: 0,
    total_time: 0,
    violations: 0,
    is_idle: true,
    last_activity_at: null,
    last_update_at: new Date().toISOString(),
    visibility_state: "visible",
    last_event: "reset",
    last_tab_switch_at: null,
    subject: String(payload.subject || ""),
    student_name: String(payload.student_name || ""),
    parent_email: String(payload.parent_email || ""),
  });

  return res.status(200).json({ success: true, message: "Monitoring state reset" });
});

app.post("/tab-switch", (req, res) => {
  const payload = req.body || {};
  const sessionId = String(payload.session_id || "").trim();

  if (!sessionId) {
    return res.status(400).json({ success: false, message: "session_id is required" });
  }

  const previous = monitorSessions.get(sessionId) || {
    session_id: sessionId,
    active_time: 0,
    total_time: 0,
    violations: 0,
    is_idle: false,
    last_activity_at: null,
    last_update_at: null,
    visibility_state: "visible",
    last_event: "init",
    last_tab_switch_at: null,
    subject: "",
    student_name: "",
    parent_email: "",
  };

  const nextViolations = Number(previous.violations || 0) + 1;
  const state = {
    ...previous,
    violations: nextViolations,
    visibility_state: "hidden",
    last_event: "tab_switch",
    last_tab_switch_at: new Date().toISOString(),
    last_update_at: new Date().toISOString(),
  };

  monitorSessions.set(sessionId, state);
  console.log("Violation recorded", { session_id: sessionId, violations: nextViolations });
  return res.status(200).json({ success: true, state, message: "Violation recorded" });
});

// Test email endpoint - for manual testing
app.post("/test-email", async (req, res) => {
  console.log("\n🧪 TEST EMAIL ENDPOINT CALLED");
  console.log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━");
  
  const testEmail = req.body?.email || process.env.SMTP_USER;
  
  const testMailOptions = {
    from: process.env.SMTP_USER,
    to: testEmail,
    subject: "🧪 AI Study Planner - Test Email",
    text: `
Hello,

This is a test email from AI Study Planner.
If you received this, the email system is working correctly!

Timestamp: ${new Date().toLocaleString()}
From: ${process.env.SMTP_USER}
To: ${testEmail}

Best Regards,
AI Study Planner Team
    `.trim(),
  };

  try {
    const info = await transporter.sendMail(testMailOptions);
    console.log("✅ Test email sent successfully!");
    console.log("Message ID:", info.messageId);
    console.log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n");
    
    return res.status(200).json({
      success: true,
      message: "Test email sent successfully",
      sentTo: testEmail,
      messageId: info.messageId,
    });
  } catch (error) {
    console.error("❌ Test email failed:", error.message);
    console.error("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n");
    
    return res.status(500).json({
      success: false,
      message: "Test email failed",
      error: error.message,
    });
  }
});

app.listen(PORT, () => {
  console.log("\n🚀 AI Study Planner Email Backend");
  console.log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━");
  console.log(`✅ Server running on port ${PORT}`);
  console.log(`📧 Gmail Account: ${process.env.SMTP_USER}`);
  console.log("📝 Endpoints:");
  console.log("  POST /send-email - Send actual email with logs");
  console.log("  POST /test-email - Send test email");
  console.log("  GET  /health    - Health check");
  console.log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n");
});
