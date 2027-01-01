"""Constants and defaults."""
DOMAIN = 'temperature_aware_control'
CONF_CONTROLLER_NAME = 'controller_name'
CONF_PRIMARY_SENSOR = 'primary_sensor'
CONF_BACKUP_SENSOR = 'backup_sensor'
CONF_BACKUP_ADJUSTMENT = 'backup_adjustment_c'
CONF_BANDS = 'temperature_bands'
CONF_INTERVAL = 'interval_minutes'
CONF_ALIGNMENT = 'clock_aligned'
CONF_STARTUP_DELAY = 'startup_delay_seconds'
DEFAULT_INTERVAL = 60
DEFAULT_ALIGNMENT = True
DEFAULT_STARTUP_DELAY = 30
DEFAULT_BANDS = [
    {'below': -20.0, 'duration_minutes': 40},
    {'below': -10.0, 'duration_minutes': 20},
    {'otherwise': True, 'duration_minutes': 0},
]
CONF_SWITCH = 'controlled_switch'
CONF_EXECUTION = 'enable_execution'
CONF_VERIFY_DELAY = 'verification_delay_seconds'
CONF_RETRIES = 'retry_attempts'
CONF_RETRY_DELAY = 'retry_delay_seconds'
CONF_MOBILE_SERVICE = 'mobile_notify_service'
