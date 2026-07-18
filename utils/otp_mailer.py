import smtplib
import secrets
import os
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText


def generate_otp() -> str:
    """Returns a cryptographically secure 6-digit numeric OTP string."""
    # secrets.randbelow(N) returns int in [0, N), so range is [100000, 999999]
    return str(secrets.randbelow(900000) + 100000)


def send_otp_email(to_email: str, otp: str) -> bool:
    """
    Sends a styled HTML OTP verification email via Gmail SMTP (TLS port 587).
    Falls back to console logging if SMTP credentials are not configured (dev mode).
    Returns True on success, False on SMTP failure.
    """
    smtp_email = os.environ.get("SMTP_EMAIL", "").strip()
    smtp_password = os.environ.get("SMTP_PASSWORD", "").strip()

    if not smtp_email or not smtp_password:
        # Development mode: log OTP to console instead of sending email
        print(f"[OTP Dev Mode] No SMTP configured. OTP for {to_email} is: {otp}")
        return True

    msg = MIMEMultipart("alternative")
    msg["Subject"] = "Your verification code - AI Research Assistant"
    msg["From"] = f"AI Research Assistant <{smtp_email}>"
    msg["To"] = to_email

    html_body = f"""
<!DOCTYPE html>
<html>
<head><meta charset="UTF-8"></head>
<body style="margin:0;padding:0;background:#0f0f10;font-family:'Segoe UI',Arial,sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0" style="background:#0f0f10;padding:40px 20px;">
    <tr>
      <td align="center">
        <table width="520" cellpadding="0" cellspacing="0"
               style="background:#1c1c1e;border-radius:16px;border:1px solid rgba(255,255,255,0.08);overflow:hidden;">

          <!-- Header -->
          <tr>
            <td style="padding:32px 36px 20px;border-bottom:1px solid rgba(255,255,255,0.06);">
              <p style="margin:0;font-size:0.8rem;color:#9aa0a6;letter-spacing:0.5px;text-transform:uppercase;">
                AI Research Assistant
              </p>
              <h1 style="margin:8px 0 0;font-size:1.4rem;font-weight:500;color:#e3e3e3;">
                Verify your email address
              </h1>
            </td>
          </tr>

          <!-- Body -->
          <tr>
            <td style="padding:28px 36px;">
              <p style="margin:0 0 24px;color:#9aa0a6;font-size:0.92rem;line-height:1.6;">
                Use the code below to complete your registration. The code is valid for
                <strong style="color:#c288f9;">10 minutes</strong>.
              </p>

              <!-- OTP Block -->
              <div style="background:rgba(122,156,248,0.07);border:1px solid rgba(122,156,248,0.2);
                          border-radius:12px;padding:30px;text-align:center;margin-bottom:24px;">
                <span style="font-size:2.8rem;font-weight:700;letter-spacing:14px;
                             color:#7a9cf8;font-family:'Courier New',monospace;">
                  {otp}
                </span>
              </div>

              <p style="margin:0 0 8px;color:#5f6368;font-size:0.8rem;line-height:1.5;">
                Do not share this code with anyone. AI Research Assistant staff will never
                ask you for this code.
              </p>
              <p style="margin:0;color:#5f6368;font-size:0.8rem;">
                If you did not request this, you can safely ignore this email.
                No account will be created.
              </p>
            </td>
          </tr>

          <!-- Footer -->
          <tr>
            <td style="padding:16px 36px;border-top:1px solid rgba(255,255,255,0.06);">
              <p style="margin:0;color:#3c4043;font-size:0.75rem;">
                Sent by AI Research Assistant &bull; Do not reply to this email
              </p>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>
"""

    msg.attach(MIMEText(html_body, "html"))

    try:
        with smtplib.SMTP("smtp.gmail.com", 587, timeout=12) as server:
            server.ehlo()
            server.starttls()
            server.login(smtp_email, smtp_password)
            server.sendmail(smtp_email, to_email, msg.as_string())
        print(f"[OTP] Verification email sent to {to_email}")
        return True
    except smtplib.SMTPAuthenticationError:
        print("[OTP] SMTP authentication failed. Check SMTP_EMAIL and SMTP_PASSWORD in .env")
        return False
    except Exception as e:
        print(f"[OTP] Email send failed: {e}")
        return False
