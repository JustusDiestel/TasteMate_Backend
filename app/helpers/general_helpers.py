import os
import random
import smtplib
from email.header import Header as EmailHeader
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr
from string import Template

from pydantic import BaseModel

from app.dependencies import get_logger


class SimpleMessage(BaseModel):
    message: str


class SMTPNotSetupException(Exception):
    pass


class MailDeliveryException(Exception):
    pass


async def send_email(template_name: str, recipient: str, subject: str, sender_title: str, params: dict) -> None:
    logger = get_logger("MAIL")

    sender = os.getenv("EMAIL_ADDRESS", None)
    sender_pw = os.getenv("EMAIL_PASSWORD", None)
    mail_server = os.getenv("SMTP_MAIL_SERVER")

    if not sender:
        logger.error("No sender configured")
        raise SMTPNotSetupException("EMAIL_ADDRESS")

    if not sender_pw:
        logger.error("No sender password configured")
        raise SMTPNotSetupException("EMAIL_PASSWORD")

    if not mail_server:
        logger.error("No smtp server configured")
        raise SMTPNotSetupException("SMTP_MAIL_SERVER")

    # Build template to send
    template_file_content = read_email_template(template_name)
    template = Template(template_file_content)

    try:
        msg = MIMEMultipart()  # create a message

        message = template.substitute(**params)

        # set up the parameters of the message

        msg["From"] = formataddr((str(EmailHeader(sender_title, "utf-8")), sender))
        msg["To"] = recipient
        msg["Subject"] = subject

        # add in the message body
        msg.attach(MIMEText(message, "plain"))

        # send the message via the server set up earlier.
        server = smtplib.SMTP_SSL(mail_server, 465)

        # Perform operations via server
        server.login(sender, sender_pw)
        server.sendmail(sender, [recipient], msg.as_string())
        server.quit()

    except Exception:
        logger.error("Exception occurred while sending email", exc_info=True)
        raise MailDeliveryException("Error while sending email")


def read_email_template(file_name: str) -> str:
    with open(f"app/assets/mail/{file_name}", "r", encoding="utf-8") as template_file:
        return template_file.read()


def random_ndigit_int(n: int) -> int:
    # allow leading zeros
    digits = "".join(random.choice("0123456789") for _ in range(n))
    return int(digits)
