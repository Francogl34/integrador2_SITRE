CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(80) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    role VARCHAR(50) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS config_threshold (
    id SERIAL PRIMARY KEY,
    category VARCHAR(50) NOT NULL,
    config_key VARCHAR(100) NOT NULL UNIQUE,
    value_numeric DOUBLE PRECISION,
    value_text VARCHAR(255),
    unit VARCHAR(30),
    description_es VARCHAR(255),
    updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS patient (
    id SERIAL PRIMARY KEY,
    national_id VARCHAR(30),
    first_name VARCHAR(80),
    last_name VARCHAR(80),
    age INTEGER NOT NULL CHECK (age >= 18),
    gender VARCHAR(20) NOT NULL,
    is_anonymous BOOLEAN NOT NULL DEFAULT FALSE,
    is_synthetic BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    soaps_code VARCHAR(40),
    sus_code VARCHAR(40),
    otb_origin VARCHAR(100),
    consultation_reason VARCHAR(200)
);

CREATE TABLE IF NOT EXISTS emergency_case (
    id SERIAL PRIMARY KEY,
    patient_id INTEGER NOT NULL REFERENCES patient(id) ON DELETE CASCADE,
    case_number VARCHAR(40) NOT NULL UNIQUE,
    status VARCHAR(30) NOT NULL DEFAULT 'admitted',
    current_level INTEGER CHECK (current_level BETWEEN 1 AND 5),
    arrived_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    triaged_at TIMESTAMP WITHOUT TIME ZONE,
    attended_at TIMESTAMP WITHOUT TIME ZONE,
    closed_at TIMESTAMP WITHOUT TIME ZONE,
    closure_reason VARCHAR(255),
    is_synthetic BOOLEAN NOT NULL DEFAULT TRUE,
    referral_destination VARCHAR(100),
    referral_reason VARCHAR(255),
    referral_form_data TEXT
);

CREATE TABLE IF NOT EXISTS vital_measurement (
    id SERIAL PRIMARY KEY,
    case_id INTEGER NOT NULL REFERENCES emergency_case(id) ON DELETE CASCADE,
    source VARCHAR(20) NOT NULL DEFAULT 'manual',
    heart_rate DOUBLE PRECISION,
    respiratory_rate DOUBLE PRECISION,
    spo2 DOUBLE PRECISION,
    systolic_bp DOUBLE PRECISION,
    diastolic_bp DOUBLE PRECISION,
    temperature DOUBLE PRECISION,
    consciousness VARCHAR(30) NOT NULL DEFAULT 'alert',
    on_oxygen BOOLEAN NOT NULL DEFAULT FALSE,
    signal_quality DOUBLE PRECISION,
    is_synthetic BOOLEAN NOT NULL DEFAULT TRUE,
    measured_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS red_flag (
    id SERIAL PRIMARY KEY,
    code VARCHAR(50) NOT NULL UNIQUE,
    category VARCHAR(50) NOT NULL,
    description_es VARCHAR(255) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS case_red_flag (
    id SERIAL PRIMARY KEY,
    case_id INTEGER NOT NULL REFERENCES emergency_case(id) ON DELETE CASCADE,
    red_flag_id INTEGER NOT NULL REFERENCES red_flag(id) ON DELETE CASCADE,
    flagged_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS triage_assessment (
    id SERIAL PRIMARY KEY,
    case_id INTEGER NOT NULL REFERENCES emergency_case(id) ON DELETE CASCADE,
    rules_level INTEGER NOT NULL,
    news2_score INTEGER NOT NULL,
    news2_level INTEGER NOT NULL,
    ml_level INTEGER,
    suggested_level INTEGER NOT NULL,
    final_level INTEGER NOT NULL,
    overridden_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    override_reason TEXT,
    ml_model_version VARCHAR(50),
    is_synthetic BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS reassessment_schedule (
    id SERIAL PRIMARY KEY,
    case_id INTEGER NOT NULL REFERENCES emergency_case(id) ON DELETE CASCADE,
    scheduled_for TIMESTAMP WITHOUT TIME ZONE NOT NULL,
    target_interval_minutes INTEGER NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    completed_at TIMESTAMP WITHOUT TIME ZONE,
    is_synthetic BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS alert (
    id SERIAL PRIMARY KEY,
    case_id INTEGER REFERENCES emergency_case(id) ON DELETE CASCADE,
    alert_type VARCHAR(40) NOT NULL,
    severity VARCHAR(20) NOT NULL,
    message_es VARCHAR(255) NOT NULL,
    acknowledged_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    acknowledged_at TIMESTAMP WITHOUT TIME ZONE,
    is_resolved BOOLEAN NOT NULL DEFAULT FALSE,
    is_synthetic BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS resource_area (
    id SERIAL PRIMARY KEY,
    area_type VARCHAR(40) NOT NULL,
    code VARCHAR(30) NOT NULL UNIQUE,
    name_es VARCHAR(100) NOT NULL,
    state VARCHAR(25) NOT NULL DEFAULT 'free',
    is_synthetic BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS equipment (
    id SERIAL PRIMARY KEY,
    equipment_type VARCHAR(40) NOT NULL,
    code VARCHAR(30) NOT NULL UNIQUE,
    location_es VARCHAR(100) NOT NULL,
    state VARCHAR(25) NOT NULL DEFAULT 'free',
    is_synthetic BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS assignment (
    id SERIAL PRIMARY KEY,
    case_id INTEGER NOT NULL REFERENCES emergency_case(id) ON DELETE CASCADE,
    doctor_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    assigned_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    released_at TIMESTAMP WITHOUT TIME ZONE,
    is_synthetic BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS case_resource_assignment (
    id SERIAL PRIMARY KEY,
    case_id INTEGER NOT NULL REFERENCES emergency_case(id) ON DELETE CASCADE,
    resource_area_id INTEGER REFERENCES resource_area(id) ON DELETE SET NULL,
    equipment_id INTEGER REFERENCES equipment(id) ON DELETE SET NULL,
    started_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ended_at TIMESTAMP WITHOUT TIME ZONE,
    is_synthetic BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS resource_status_history (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    resource_area_id INTEGER REFERENCES resource_area(id) ON DELETE CASCADE,
    equipment_id INTEGER REFERENCES equipment(id) ON DELETE CASCADE,
    old_state VARCHAR(30) NOT NULL,
    new_state VARCHAR(30) NOT NULL,
    reason VARCHAR(255),
    changed_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS audit_log (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    action VARCHAR(80) NOT NULL,
    entity_name VARCHAR(80) NOT NULL,
    entity_id INTEGER,
    old_values JSON,
    new_values JSON,
    ip_address VARCHAR(45),
    reason TEXT,
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS event_log (
    id SERIAL PRIMARY KEY,
    event_type VARCHAR(80) NOT NULL,
    payload JSON,
    emitted_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_patient_national_id ON patient(national_id);
CREATE INDEX IF NOT EXISTS idx_emergency_case_status ON emergency_case(status);
CREATE INDEX IF NOT EXISTS idx_emergency_case_level ON emergency_case(current_level);
CREATE INDEX IF NOT EXISTS idx_vital_measurement_case_id ON vital_measurement(case_id);
CREATE INDEX IF NOT EXISTS idx_alert_resolved ON alert(is_resolved);

INSERT INTO config_threshold (category, config_key, value_numeric, unit, description_es, updated_at) VALUES
('target_times', 'target_time_level_1_minutes', 0.0, 'minutos', 'Tiempo objetivo de atencion para Nivel 1 (Resucitacion)', CURRENT_TIMESTAMP),
('target_times', 'target_time_level_2_minutes', 10.0, 'minutos', 'Tiempo objetivo de atencion para Nivel 2 (Emergencia)', CURRENT_TIMESTAMP),
('target_times', 'target_time_level_3_minutes', 60.0, 'minutos', 'Tiempo objetivo de atencion para Nivel 3 (Urgencia)', CURRENT_TIMESTAMP),
('target_times', 'target_time_level_4_minutes', 120.0, 'minutos', 'Tiempo objetivo de atencion para Nivel 4 (Urgencia Menor)', CURRENT_TIMESTAMP),
('target_times', 'target_time_level_5_minutes', 240.0, 'minutos', 'Tiempo objetivo de atencion para Nivel 5 (No Urgente)', CURRENT_TIMESTAMP),
('reassessment', 'reassessment_interval_level_2_minutes', 15.0, 'minutos', 'Intervalo de reevaluacion clinica para Nivel 2', CURRENT_TIMESTAMP),
('reassessment', 'reassessment_interval_level_3_minutes', 30.0, 'minutos', 'Intervalo de reevaluacion clinica para Nivel 3', CURRENT_TIMESTAMP),
('reassessment', 'reassessment_interval_level_4_minutes', 60.0, 'minutos', 'Intervalo de reevaluacion clinica para Nivel 4', CURRENT_TIMESTAMP),
('reassessment', 'reassessment_interval_level_5_minutes', 120.0, 'minutos', 'Intervalo de reevaluacion clinica para Nivel 5', CURRENT_TIMESTAMP),
('capacity', 'area_saturation_threshold_percent', 85.0, '%', 'Porcentaje de ocupacion de area para alerta de saturacion', CURRENT_TIMESTAMP),
('rppg', 'rppg_min_snr_db', 1.5, 'dB', 'Umbral minimo de SNR para aceptar senal rPPG de camara', CURRENT_TIMESTAMP),
('vital_extremes', 'extreme_hr_low', 40.0, 'lpm', 'Frecuencia cardiaca minima critica para Nivel 1 inmediato', CURRENT_TIMESTAMP),
('vital_extremes', 'extreme_hr_high', 140.0, 'lpm', 'Frecuencia cardiaca maxima critica para Nivel 1 inmediato', CURRENT_TIMESTAMP),
('vital_extremes', 'extreme_spo2_low', 85.0, '%', 'Saturacion de oxigeno minima critica para Nivel 1 inmediato', CURRENT_TIMESTAMP),
('vital_extremes', 'extreme_sbp_low', 80.0, 'mmHg', 'Presion arterial sistolica minima critica para Nivel 1 inmediato', CURRENT_TIMESTAMP),
('triage_mapping', 'news2_level_1_min_score', 7.0, 'puntos', 'Puntaje NEWS2 minimo para sugerir Nivel 1', CURRENT_TIMESTAMP),
('triage_mapping', 'news2_level_2_min_score', 5.0, 'puntos', 'Puntaje NEWS2 minimo para sugerir Nivel 2', CURRENT_TIMESTAMP),
('triage_mapping', 'news2_level_3_min_score', 3.0, 'puntos', 'Puntaje NEWS2 minimo para sugerir Nivel 3', CURRENT_TIMESTAMP),
('triage_mapping', 'news2_level_4_min_score', 1.0, 'puntos', 'Puntaje NEWS2 minimo para sugerir Nivel 4', CURRENT_TIMESTAMP)
ON CONFLICT (config_key) DO NOTHING;

INSERT INTO red_flag (code, category, description_es, is_active) VALUES
('RF_AIRWAY_COMPROMISE', 'via_aerea', 'Obstruccion de via aerea o paro respiratorio inminente', TRUE),
('RF_SEVERE_RESP_DISTRESS', 'respiratorio', 'Dificultad respiratoria severa o cianosis central', TRUE),
('RF_SHOCK_SIGNS', 'circulatorio', 'Signos de shock hemodinamico o sangrado exanguinante', TRUE),
('RF_UNRESPONSIVE', 'neurologico', 'Paciente inconsciente o sin respuesta (Escala AVPU: U)', TRUE),
('RF_ACTIVE_SEIZURE', 'neurologico', 'Convulsion activa o estado post-ictal con coma', TRUE),
('RF_CHEST_PAIN_ISCHEMIC', 'cardiovascular', 'Dolor toracico agudo opresivo con sospecha de sindrome coronario', TRUE),
('RF_ACUTE_STROKE_DEFICIT', 'neurologico', 'Deficit neurologico focal agudo (sospecha de ACV)', TRUE)
ON CONFLICT (code) DO NOTHING;

INSERT INTO resource_area (area_type, code, name_es, state, is_synthetic) VALUES
('emergency_bed', 'C-EMG-01', 'Cubiculo 1 - Reanimacion y Paro (CSI Sarcobamba)', 'occupied', TRUE),
('emergency_bed', 'C-EMG-02', 'Cubiculo 2 - Procedimientos y Suturas (CSI Sarcobamba)', 'occupied', TRUE),
('emergency_bed', 'C-EMG-03', 'Cubiculo 3 - Hidratacion y Oxigeno (CSI Sarcobamba)', 'free', TRUE),
('emergency_bed', 'C-EMG-04', 'Cama Urgencias Red 2do Nivel (Hosp. del Norte)', 'occupied', TRUE),
('emergency_bed', 'C-EMG-05', 'Cama Urgencias Red 2do Nivel (Hosp. del Norte)', 'free', TRUE),
('emergency_bed', 'C-EMG-06', 'Cama Urgencias Red 2do Nivel (Hosp. del Sur)', 'free', TRUE),
('emergency_bed', 'C-EMG-07', 'Cama Urgencias Red 2do Nivel (Hosp. del Sur)', 'free', TRUE),
('emergency_bed', 'C-EMG-08', 'Cama Urgencias Red 3er Nivel (Hosp. Viedma)', 'occupied', TRUE),
('emergency_bed', 'C-EMG-09', 'Cama Urgencias Red 3er Nivel (Hosp. Viedma)', 'free', TRUE),
('emergency_bed', 'C-EMG-10', 'Cama Urgencias Red 3er Nivel (Hosp. Viedma)', 'cleaning', TRUE),
('observation_bed', 'C-OBS-01', 'Cama Observacion Corta Adultos 01 (CSI Sarcobamba)', 'occupied', TRUE),
('observation_bed', 'C-OBS-02', 'Cama Observacion Corta Adultos 02 (CSI Sarcobamba)', 'free', TRUE),
('observation_bed', 'C-OBS-03', 'Cama Observacion Corta Adultos 03 (CSI Sarcobamba)', 'free', TRUE),
('observation_bed', 'C-OBS-04', 'Cama Observacion Corta Adultos 04 (CSI Sarcobamba)', 'free', TRUE),
('observation_bed', 'C-OBS-05', 'Cama Observacion Materno-Obstetrica 01 (CSI Sarcobamba)', 'occupied', TRUE),
('observation_bed', 'C-OBS-06', 'Cama Observacion Materno-Obstetrica 02 (CSI Sarcobamba)', 'free', TRUE),
('procedure_room', 'SP-01', 'Sala de Curaciones y Suturas (CSI Sarcobamba)', 'free', TRUE),
('procedure_room', 'SP-02', 'Sala de Inmovilizacion y Lavados (CSI Sarcobamba)', 'free', TRUE),
('operating_room', 'QX-01', 'Quirofano Red 2do Nivel Hosp. del Norte 01', 'occupied', TRUE),
('operating_room', 'QX-02', 'Quirofano Red 2do Nivel Hosp. del Norte 02', 'free', TRUE),
('operating_room', 'QX-03', 'Quirofano Red 3er Nivel Hosp. Viedma 01', 'occupied', TRUE),
('operating_room', 'QX-04', 'Quirofano Red 3er Nivel Hosp. Viedma 02', 'free', TRUE),
('icu_bed', 'C-UTI-01', 'Cama UTI Red Referencia 3er Nivel Hosp. Viedma 01', 'occupied', TRUE),
('icu_bed', 'C-UTI-02', 'Cama UTI Red Referencia 3er Nivel Hosp. Viedma 02', 'occupied', TRUE),
('icu_bed', 'C-UTI-03', 'Cama UTI Red Referencia 3er Nivel Hosp. Viedma 03', 'occupied', TRUE),
('icu_bed', 'C-UTI-04', 'Cama UTI Red Referencia 3er Nivel Hosp. Viedma 04', 'occupied', TRUE),
('icu_bed', 'C-UTI-05', 'Cama UTI Red Referencia 3er Nivel Hosp. Viedma 05', 'occupied', TRUE),
('icu_bed', 'C-UTI-06', 'Cama UTI Red Referencia 3er Nivel Hosp. Viedma 06', 'occupied', TRUE),
('icu_bed', 'C-UTI-07', 'Cama UTI Red Referencia 3er Nivel Hosp. Viedma 07', 'occupied', TRUE),
('icu_bed', 'C-UTI-08', 'Cama UTI Red Referencia 3er Nivel Hosp. Viedma 08', 'free', TRUE)
ON CONFLICT (code) DO NOTHING;

INSERT INTO equipment (equipment_type, code, location_es, state, is_synthetic) VALUES
('monitor', 'MON-01', 'Cubiculo 1 - Reanimacion (CSI Sarcobamba)', 'occupied', TRUE),
('monitor', 'MON-02', 'Cubiculo 2 - Procedimientos (CSI Sarcobamba)', 'occupied', TRUE),
('monitor', 'MON-03', 'Cubiculo 3 - Hidratacion (CSI Sarcobamba)', 'free', TRUE),
('defibrillator', 'DESF-01', 'Carro de Paro Urgencias 24h (CSI Sarcobamba)', 'free', TRUE),
('xray_portable', 'RX-01', 'Servicio de Radiologia (Mar/Jue 08:00-20:00)', 'free', TRUE),
('ultrasound', 'ECO-01', 'Servicio de Ecografia (Mar/Jue 08:00-20:00)', 'free', TRUE),
('ventilator', 'VM-01', 'Movil AMB-01 de Traslado / Soporte Vital', 'free', TRUE)
ON CONFLICT (code) DO NOTHING;

INSERT INTO users (username, password_hash, full_name, role, is_active, created_at) VALUES
('nurse1', 'pbkdf2:sha256:1000000$ORqX97AoDR2XjYwZ$e985f32f38b33c48d5fa0726786cffdf502d53d6bfa7e7a093b4373e33c6c4af', 'Lic. Maria Quispe (Enfermeria Triaje)', 'nurse', TRUE, CURRENT_TIMESTAMP),
('doctor1', 'pbkdf2:sha256:1000000$zx9FAAtHFyGfx4yh$a686b6a0e942e4f00c2124171744389283dab45040f4774c85e7d83e7978c139', 'Dr. Carlos Mamani (Medico de Guardia)', 'doctor', TRUE, CURRENT_TIMESTAMP),
('manager1', 'pbkdf2:sha256:1000000$fPbTtCzdwhaQmJRi$1056c25a04ed298f2b84e2a3af63e280a43f33c655a34f08cac65f3bb67b15af', 'Lic. Roberto Vargas (Jefe de Area y Recursos)', 'area_manager', TRUE, CURRENT_TIMESTAMP),
('director1', 'pbkdf2:sha256:1000000$EViyDWrG9YUCRcbP$e73e7ddcbfc9c0f947069483925fbb4e3e42e166652db9a52450663867a01946', 'Dra. Elena Rojas (Directora CSI Sarcobamba)', 'director', TRUE, CURRENT_TIMESTAMP),
('admin1', 'pbkdf2:sha256:1000000$I7BPVyu11sgOxsJD$aa0d664a895b6b3d56c84c7c2f08108fe7c8d439c2711e6cf17e4945044120ad', 'Ing. Sistemas (Administrador SITRE)', 'admin', TRUE, CURRENT_TIMESTAMP)
ON CONFLICT (username) DO NOTHING;

INSERT INTO patient (national_id, first_name, last_name, age, gender, is_anonymous, is_synthetic, created_at, soaps_code, sus_code, otb_origin, consultation_reason) VALUES
('4829104 CB', 'Juan Carlos', 'Choque Mamani', 58, 'Masculino', FALSE, TRUE, CURRENT_TIMESTAMP, 'SOAPS-2026-10041', 'SUS-CBBA-48291', 'OTB Sarcobamba', 'Traumatismo Craneoencefalico / Herida en Cabeza / Sutura'),
('5910283 CB', 'Martha', 'Condori Flores', 42, 'Femenino', FALSE, TRUE, CURRENT_TIMESTAMP, 'SOAPS-2026-10042', 'SUS-CBBA-59102', 'OTB Condebamba', 'Infeccion Respiratoria Aguda (IRA) / Disnea / Neumonia'),
('6728190 CB', 'Pedro', 'Torrez Camacho', 34, 'Masculino', FALSE, TRUE, CURRENT_TIMESTAMP, 'SOAPS-2026-10043', 'SUS-CBBA-67281', 'OTB Villa Busch', 'Mordedura Canina / Curacion y Sutura (Sospecha Rabia)'),
('7391045 CB', 'Carmen', 'Villarroel Rocha', 29, 'Femenino', FALSE, TRUE, CURRENT_TIMESTAMP, 'SOAPS-2026-10044', 'SUS-CBBA-73910', 'OTB Sarco Central', 'Gastroenteritis Aguda / Deshidratacion / Diarrea');
