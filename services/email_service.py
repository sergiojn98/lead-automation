"""Servicio de envío de emails via SMTP."""

import logging
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Optional

from utils.config import settings

logger = logging.getLogger(__name__)


class EmailService:
    def __init__(self) -> None:
        self.host = settings.SMTP_HOST
        self.port = settings.SMTP_PORT
        self.user = settings.SMTP_USER
        self.password = settings.SMTP_PASSWORD
        self.from_addr = settings.EMAIL_FROM

    def enviar(
        self,
        destinatario: str,
        asunto: str,
        cuerpo_html: str,
        cuerpo_texto: Optional[str] = None,
    ) -> bool:
        """Envía un email y retorna True si fue exitoso."""
        if not all([self.host, self.user, self.password, self.from_addr]):
            logger.warning("Email no configurado. Mensaje no enviado a %s", destinatario)
            return False

        mensaje = MIMEMultipart("alternative")
        mensaje["Subject"] = asunto
        mensaje["From"] = self.from_addr
        mensaje["To"] = destinatario

        if cuerpo_texto:
            mensaje.attach(MIMEText(cuerpo_texto, "plain", "utf-8"))
        mensaje.attach(MIMEText(cuerpo_html, "html", "utf-8"))

        try:
            with smtplib.SMTP(self.host, self.port, timeout=30) as server:
                server.ehlo()
                server.starttls()
                server.login(self.user, self.password)
                server.sendmail(self.from_addr, destinatario, mensaje.as_string())

            logger.info("Email enviado a %s | asunto: %s", destinatario, asunto)
            return True

        except smtplib.SMTPException as exc:
            logger.error("Error SMTP al enviar a %s: %s", destinatario, exc)
            return False

    def notificar_lead_hot(self, datos_lead: dict, score: float) -> bool:
        """Envía alerta cuando se detecta un lead HOT."""
        destinatario = settings.EMAIL_NOTIFICACION_DESTINO
        if not destinatario:
            return False

        asunto = f"🔥 Lead HOT detectado: {datos_lead.get('empresa', datos_lead.get('email'))}"
        html = f"""
        <h2>Lead HOT detectado</h2>
        <p><strong>Email:</strong> {datos_lead.get('email')}</p>
        <p><strong>Nombre:</strong> {datos_lead.get('nombre', 'N/A')}</p>
        <p><strong>Empresa:</strong> {datos_lead.get('empresa', 'N/A')}</p>
        <p><strong>Cargo:</strong> {datos_lead.get('cargo', 'N/A')}</p>
        <p><strong>Score IA:</strong> {score:.1f}/100</p>
        <p><strong>Fuente:</strong> {datos_lead.get('fuente', 'N/A')}</p>
        """
        return self.enviar(destinatario, asunto, html)
