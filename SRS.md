# Software Requirements Specification (SRS) — PulseFlow

**Project Name:** PulseFlow  
**Facility:** Kigali Health Centre, Rwanda  
**Version:** 1.0.0  
**Date:** March 26, 2026  

---

## 1. Introduction
### 1.1 Purpose
The purpose of this document is to provide a comprehensive description of the PulseFlow Queue Management System. It outlines the system's functions, requirements, and design to ensure all stakeholders have a clear understanding of the solution.

### 1.2 System Description
PulseFlow is a digital, real-time queue management system designed to optimize patient flow in clinical environments. It replaces manual paper-based systems with a synchronized digital ecosystem comprising a patient kiosk, staff dashboards, and public displays.

---

## 2. Problem Statement
### 2.1 The Problem
Medical facilities in high-density areas often face chaotic waiting room environments. Manual queue management leads to:
- **Patient Frustration**: Lack of transparency regarding wait times.
- **Staff Inefficiency**: Doctors and nurses spending time managing the crowd instead of treating patients.
- **Inaccurate Priority**: Critical cases (emergencies) getting lost in a First-In-First-Out (FIFO) paper trail.

### 2.2 Why is it a problem?
Inefficient queueing directly impacts healthcare delivery quality. Delays in identifying emergency cases can lead to worsened patient outcomes, while crowded waiting areas increase the risk of cross-infection and staff burnout.

---

## 3. Proposed Solution
PulseFlow provides a full-stack digital solution that:
1.  **Automates Registration**: Self-service kiosks reduce reception bottlenecks.
2.  **Intelligent Sorting**: Automatically prioritizes Emergency and Priority (Elderly/Pregnant) cases over regular visits.
3.  **Real-time Transparency**: Public display boards and personal ticket tracking keep patients informed.
4.  **Operational Insights**: Admin dashboards provide data on service times and bottleneck periods.

---

## 4. Actors and Processes
### 4.1 System Actors
- **Patient**: Registers at the kiosk, receives a ticket, and waits for their turn.
- **Staff (Doctor/Nurse)**: Views the queue, calls the next patient, and marks them as served.
- **Admin (Clinic Manager)**: Manages users, resets sessions, and reviews audit logs/reports.

### 4.2 Core Processes
1.  **Registration**: Patient enters name/phone and selects priority level.
2.  **Queueing**: System assigns a ticket number and calculates position/wait time.
3.  **Calling**: Staff clicks "Call Next"; system updates the public display and triggers an audio chime.
4.  **Consultation**: Staff interacts with the patient, adding notes if necessary.
5.  **Completion**: Staff marks the patient as "Served" or "No-Show".
6.  **Reporting**: Admin exports session data for clinic performance analysis.

---

## 5. Functional Requirements
- **FR1**: The system shall allow patients to register with name, phone, and priority status.
- **FR2**: The system shall generate a unique ticket number per session.
- **FR3**: The system shall sort the queue based on priority (Emergency > Priority > Regular) then by time.
- **FR4**: The system shall provide a staff dashboard for calling and managing patients.
- **FR5**: The system shall update a public display board in real-time when a patient is called.
- **FR6**: The system shall require authentication for staff and admin access.
- **FR7**: The system shall log all significant actions for auditing purposes.

---

## 6. System Design
### 6.1 Architecture
PulseFlow uses a **Client-Server architecture**:
- **Backend**: Python/Flask handling business logic and SQLite persistence.
- **Frontend**: Vanilla HTML/CSS/JS using a polling mechanism for real-time updates.
- **UI/UX**: Cinematic "City Night" theme designed for high visibility and reduced eye strain in clinical settings.

### 6.2 Data Model
- **Patients**: Persistent identity records.
- **Queue Tickets**: Session-specific records linking patients to their current visit status.
- **Audit Logs**: Immutable record of all system interactions.
