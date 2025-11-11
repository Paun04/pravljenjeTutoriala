sima_location = [0,0]

normalized_left = [0,0] # get all data support varijabla ne diraj

sima_pocetni_vektor = [0,-1]

sima_location_l = [-25,0] # lokacija levog senzora
sima_location_r = [25,0] # lokacija desnog senzora
sima_rotation = 0


# CURRENT WANTED POSITION
wanted_location = [0,0]
wanted_rotation = 0


# PID STUFF
left_motor_speed_pid = 0 # kontrolise brzinu levog motora
right_motor_speed_pid = 0 # kontrolise brzinu desnog motora
movement_speed = 0  # kontrolise overall brzinu kretanja


# Optical sensor specs
polling_interval_hz = 2_000_000
min_squal = 20
max_delta = 2000
cpi_default = 1600
l_sensor_pin = 25
r_sensor_pin = 24
sensor_debug = True