CREATE DATABASE IF NOT EXISTS LungCancer CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE LungCancer;

CREATE TABLE IF NOT EXISTS users (
  user_id INT AUTO_INCREMENT PRIMARY KEY,
  full_name VARCHAR(150) NOT NULL,
  email VARCHAR(190) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  role ENUM('Doctor','Admin') NOT NULL DEFAULT 'Doctor',
  dob DATE NULL,
  address TEXT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS patients (
  patient_id INT AUTO_INCREMENT PRIMARY KEY,
  first_name VARCHAR(100) NOT NULL,
  last_name VARCHAR(100) NOT NULL,
  dob DATE NULL,
  email VARCHAR(190) NOT NULL UNIQUE,
  phone VARCHAR(30) NULL,
  gender VARCHAR(30) NULL,
  address TEXT NULL,
  medical_conditions TEXT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS appointments (
  appointment_id INT AUTO_INCREMENT PRIMARY KEY,
  patient_id INT NOT NULL,
  doctor_id INT NOT NULL,
  appointment_time DATETIME NOT NULL,
  reason TEXT NULL,
  status ENUM('Pending','Confirmed','Completed','Cancelled') NOT NULL DEFAULT 'Pending',
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_appointment_patient FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE,
  CONSTRAINT fk_appointment_doctor FOREIGN KEY (doctor_id) REFERENCES users(user_id) ON DELETE RESTRICT,
  INDEX idx_doctor_time (doctor_id, appointment_time),
  INDEX idx_patient_time (patient_id, appointment_time)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS medical_history (
  history_id INT AUTO_INCREMENT PRIMARY KEY,
  patient_id INT NOT NULL,
  recorded_by INT NULL,
  record_date DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  category VARCHAR(80) NOT NULL DEFAULT 'General',
  description TEXT NOT NULL,
  notes TEXT NULL,
  CONSTRAINT fk_history_patient FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE,
  CONSTRAINT fk_history_user FOREIGN KEY (recorded_by) REFERENCES users(user_id) ON DELETE SET NULL,
  INDEX idx_history_patient_date (patient_id, record_date)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS scan_reports (
  report_id INT AUTO_INCREMENT PRIMARY KEY,
  patient_id INT NULL,
  uploaded_filename VARCHAR(255) NOT NULL,
  predicted_class VARCHAR(100) NOT NULL,
  confidence DECIMAL(7,4) NOT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_report_patient FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE SET NULL
) ENGINE=InnoDB;
