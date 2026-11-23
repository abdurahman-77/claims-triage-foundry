"""OpenTelemetry -> Application Insights via azure-monitor-opentelemetry."""

import logging
import os

from claims_triage import framework
from claims_triage.config import Settings

logger = logging.getLogger(__name__)


def configure_telemetry(settings: Settings) -> None:
    logging.basicConfig(level=logging.INFO)
    if not settings.applicationinsights_connection_string:
        logger.warning("APPLICATIONINSIGHTS_CONNECTION_STRING not set; telemetry disabled")
        return

    from azure.monitor.opentelemetry import configure_azure_monitor

    os.environ.setdefault("OTEL_SERVICE_NAME", settings.otel_service_name)
    configure_azure_monitor(
        connection_string=settings.applicationinsights_connection_string,
        logger_name="claims_triage",
    )
    framework.enable_framework_instrumentation()
