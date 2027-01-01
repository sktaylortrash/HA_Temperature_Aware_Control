"""Constants and defaults."""
DOMAIN = 'temperature_aware_control'
CONF_CONTROLLER_NAME = 'controller_name'
CONF_PRIMARY_SENSOR = 'primary_sensor'
CONF_BACKUP_SENSOR = 'backup_sensor'
CONF_BACKUP_ADJUSTMENT = 'backup_adjustment_c'
CONF_BANDS = 'temperature_bands'
DEFAULT_BANDS = [
    {'below': -20.0, 'duration_minutes': 40},
    {'below': -10.0, 'duration_minutes': 20},
    {'otherwise': True, 'duration_minutes': 0},
]
