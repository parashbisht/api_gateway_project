const API = "/api/v1";
const TOKEN_KEY = "clinic_access_token";

const authPanel = document.querySelector("#auth-panel");
const dashboard = document.querySelector("#dashboard");
const authForm = document.querySelector("#auth-form");
const authTitle = document.querySelector("#auth-title");
const authSubmit = document.querySelector("#auth-submit");
const notice = document.querySelector("#notice");
const doctorList = document.querySelector("#doctor-list");
const appointmentList = document.querySelector("#appointment-list");
const providerTools = document.querySelector("#provider-tools");

let authMode = "login";
let accessToken = localStorage.getItem(TOKEN_KEY);
let currentUser = null;
let noticeTimer;

function showNotice(message, isError = false) {
  notice.textContent = message;
  notice.hidden = false;
  notice.classList.toggle("is-error", isError);
  window.clearTimeout(noticeTimer);
  noticeTimer = window.setTimeout(() => { notice.hidden = true; }, 6000);
}

async function api(path, options = {}) {
  const headers = new Headers(options.headers || {});
  if (accessToken) headers.set("Authorization", `Bearer ${accessToken}`);
  if (options.body && !(options.body instanceof URLSearchParams)) {
    headers.set("Content-Type", "application/json");
  }
  const response = await fetch(`${API}${path}`, { ...options, headers });
  const body = response.status === 204 ? null : await response.json().catch(() => null);
  if (!response.ok) {
    const message = body?.detail || body?.error?.message || `Request failed (${response.status})`;
    if (response.status === 401 && accessToken) signOut(false);
    throw new Error(message);
  }
  return body;
}

function setAuthMode(mode) {
  authMode = mode;
  authTitle.textContent = mode === "login" ? "Sign in to your account" : "Create your patient account";
  authSubmit.textContent = mode === "login" ? "Sign in" : "Create account";
  document.querySelector("#auth-password").autocomplete = mode === "login" ? "current-password" : "new-password";
  document.querySelectorAll("[data-auth-mode]").forEach((button) => {
    button.classList.toggle("is-active", button.dataset.authMode === mode);
  });
}

function signOut(showMessage = true) {
  accessToken = null;
  currentUser = null;
  localStorage.removeItem(TOKEN_KEY);
  dashboard.hidden = true;
  authPanel.hidden = false;
  if (showMessage) showNotice("You have signed out.");
}

function makeElement(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}

function makeButton(text, className, action) {
  const button = makeElement("button", `button ${className}`, text);
  button.type = "button";
  button.addEventListener("click", action);
  return button;
}

function dateTime(value) {
  return new Date(value).toLocaleString(undefined, {
    weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit",
  });
}

function todayString() {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
}

function setDateDefaults() {
  const today = todayString();
  const searchDate = document.querySelector("#search-date");
  searchDate.min = today;
  searchDate.value = today;
}

async function loadDoctors() {
  doctorList.replaceChildren(makeElement("p", "muted", "Loading doctors…"));
  try {
    const doctors = await api("/doctors");
    doctorList.replaceChildren();
    if (!doctors.length) {
      doctorList.append(makeElement("p", "muted", "No active doctor profiles are available yet."));
      return;
    }
    for (const doctor of doctors) {
      const card = makeElement("article", "doctor-card");
      const top = makeElement("div", "doctor-top");
      const details = makeElement("div");
      details.append(
        makeElement("h3", "", doctor.email),
        makeElement("p", "doctor-email", doctor.license_number ? `License ${doctor.license_number}` : "Clinic doctor"),
      );
      top.append(details, makeElement("span", "specialty-pill", doctor.specialization));
      card.append(top);
      if (doctor.bio) card.append(makeElement("p", "doctor-bio", doctor.bio));
      if (doctor.consultation_fee !== null) {
        card.append(makeElement("p", "doctor-email", `Consultation fee: ${doctor.consultation_fee}`));
      }
      const actions = makeElement("div", "doctor-actions");
      actions.append(makeButton("View available times", "button-secondary", () => loadSlots(doctor, card)));
      card.append(actions);
      doctorList.append(card);
    }
  } catch (error) {
    doctorList.replaceChildren(makeElement("p", "muted", error.message));
  }
}

async function loadSlots(doctor, card) {
  const date = document.querySelector("#search-date").value;
  if (!date) return showNotice("Choose a date first.", true);
  const slotList = makeElement("div", "slot-list");
  slotList.append(makeElement("span", "muted", "Loading available times…"));
  const oldList = card.querySelector(".slot-list");
  if (oldList) oldList.replaceWith(slotList);
  else card.append(slotList);
  try {
    const slots = await api(`/doctors/${doctor.user_id}/slots?date=${encodeURIComponent(date)}`);
    slotList.replaceChildren();
    if (!slots.length) {
      slotList.append(makeElement("span", "muted", "No open times for this date."));
      return;
    }
    for (const slot of slots) {
      const timeLabel = new Date(slot.starts_at).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
      if (currentUser.role !== "patient") {
        slotList.append(makeElement("span", "slot-button", timeLabel));
        continue;
      }
      const button = makeElement("button", "slot-button", timeLabel);
      button.type = "button";
      button.title = `Book ${dateTime(slot.starts_at)}`;
      button.addEventListener("click", async () => {
        button.disabled = true;
        try {
          await api("/appointments", {
            method: "POST",
            body: JSON.stringify({ doctor_id: doctor.user_id, starts_at: slot.starts_at }),
          });
          showNotice(`Appointment booked with ${doctor.email}.`);
          await Promise.all([loadAppointments(), loadSlots(doctor, card)]);
        } catch (error) {
          showNotice(error.message, true);
          button.disabled = false;
        }
      });
      slotList.append(button);
    }
  } catch (error) {
    slotList.replaceChildren(makeElement("span", "muted", error.message));
  }
}

async function loadAppointments() {
  appointmentList.replaceChildren(makeElement("p", "muted", "Loading appointments…"));
  try {
    const appointments = await api("/appointments/me");
    appointmentList.replaceChildren();
    if (!appointments.length) {
      appointmentList.append(makeElement("p", "muted", "No appointments yet. Book a time with a doctor to get started."));
      return;
    }
    for (const appointment of appointments) {
      const card = makeElement("article", "appointment-card");
      const top = makeElement("div", "appointment-top");
      const details = makeElement("div");
      details.append(
        makeElement("h3", "", `Doctor #${appointment.doctor_id}`),
        makeElement("p", "appointment-detail", dateTime(appointment.starts_at)),
      );
      top.append(details, makeElement("span", `status-pill${appointment.status === "cancelled" ? " is-cancelled" : ""}`, appointment.status));
      card.append(top);
      if (appointment.status === "scheduled" && currentUser.role === "patient") {
        const actions = makeElement("div", "appointment-actions");
        actions.append(makeButton("Cancel", "button-danger", () => cancelAppointment(appointment.id)));
        actions.append(makeButton("Reschedule", "button-quiet", () => showReschedule(appointment, card)));
        card.append(actions);
      }
      appointmentList.append(card);
    }
  } catch (error) {
    appointmentList.replaceChildren(makeElement("p", "muted", error.message));
  }
}

async function cancelAppointment(appointmentId) {
  if (!window.confirm("Cancel this appointment?")) return;
  try {
    await api(`/appointments/${appointmentId}/cancel`, { method: "PATCH" });
    showNotice("Appointment cancelled. Its time is now available again.");
    await Promise.all([loadAppointments(), loadDoctors()]);
  } catch (error) {
    showNotice(error.message, true);
  }
}

function showReschedule(appointment, card) {
  const tools = makeElement("div", "reschedule-tools");
  const date = document.createElement("input");
  date.className = "reschedule-date";
  date.type = "date";
  date.min = todayString();
  date.value = document.querySelector("#search-date").value;
  date.setAttribute("aria-label", "New appointment date");
  const findButton = makeButton("Find new times", "button-secondary", async () => {
    if (!date.value) return showNotice("Choose a date first.", true);
    const slots = makeElement("div", "slot-list");
    slots.append(makeElement("span", "muted", "Loading available times…"));
    const priorSlots = tools.querySelector(".slot-list");
    if (priorSlots) priorSlots.replaceWith(slots);
    else tools.append(slots);
    try {
      const available = await api(`/doctors/${appointment.doctor_id}/slots?date=${encodeURIComponent(date.value)}`);
      slots.replaceChildren();
      if (!available.length) {
        slots.append(makeElement("span", "muted", "No open times for this date."));
        return;
      }
      for (const slot of available) {
        const button = makeElement("button", "slot-button", new Date(slot.starts_at).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }));
        button.type = "button";
        button.addEventListener("click", async () => {
          try {
            await api(`/appointments/${appointment.id}/reschedule`, {
              method: "PATCH",
              body: JSON.stringify({ starts_at: slot.starts_at }),
            });
            showNotice("Appointment rescheduled.");
            await loadAppointments();
          } catch (error) {
            showNotice(error.message, true);
          }
        });
        slots.append(button);
      }
    } catch (error) {
      slots.replaceChildren(makeElement("span", "muted", error.message));
    }
  });
  tools.append(date, findButton);
  const existing = card.querySelector(".reschedule-tools");
  if (existing) existing.remove();
  card.append(tools);
}

function showProviderTools() {
  const isProvider = currentUser.role === "doctor" || currentUser.role === "admin";
  providerTools.hidden = !isProvider;
  if (isProvider) {
    const userIdWrap = document.querySelector("#profile-user-id-wrap");
    const userIdInput = document.querySelector("#profile-user-id");
    userIdWrap.hidden = currentUser.role !== "admin";
    userIdInput.required = currentUser.role === "admin";
  }
}

async function enterDashboard() {
  currentUser = await api("/auth/me");
  authPanel.hidden = true;
  dashboard.hidden = false;
  document.querySelector("#account-label").textContent = `${currentUser.email} · ${currentUser.role}`;
  showProviderTools();
  setDateDefaults();
  await Promise.all([loadDoctors(), loadAppointments()]);
}

document.querySelectorAll("[data-auth-mode]").forEach((button) => {
  button.addEventListener("click", () => setAuthMode(button.dataset.authMode));
});

authForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  authSubmit.disabled = true;
  const email = document.querySelector("#auth-email").value.trim();
  const password = document.querySelector("#auth-password").value;
  try {
    if (authMode === "register") {
      await api("/auth/register", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
    }
    const credentials = new URLSearchParams({ username: email, password });
    const result = await api("/auth/login", { method: "POST", body: credentials });
    accessToken = result.access_token;
    localStorage.setItem(TOKEN_KEY, accessToken);
    await enterDashboard();
    showNotice(authMode === "register" ? "Account created. You are signed in." : "Signed in successfully.");
  } catch (error) {
    showNotice(error.message, true);
  } finally {
    authSubmit.disabled = false;
  }
});

document.querySelector("#logout-button").addEventListener("click", () => signOut());
document.querySelector("#refresh-appointments").addEventListener("click", loadAppointments);
document.querySelector("#search-date").addEventListener("change", loadDoctors);

document.querySelector("#profile-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const payload = {
    specialization: document.querySelector("#profile-specialization").value.trim(),
    license_number: document.querySelector("#profile-license").value.trim() || null,
    bio: document.querySelector("#profile-bio").value.trim() || null,
  };
  const fee = document.querySelector("#profile-fee").value;
  if (fee !== "") payload.consultation_fee = Number(fee);
  if (currentUser.role === "admin") payload.user_id = Number(document.querySelector("#profile-user-id").value);
  try {
    await api("/doctors", { method: "POST", body: JSON.stringify(payload) });
    showNotice("Doctor profile created.");
    event.target.reset();
    await loadDoctors();
  } catch (error) {
    showNotice(error.message, true);
  }
});

document.querySelector("#availability-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const doctorId = currentUser.role === "doctor" ? currentUser.id : Number(document.querySelector("#profile-user-id").value);
  if (!doctorId) return showNotice("For admin setup, enter the doctor's user ID above first.", true);
  const payload = {
    day_of_week: Number(document.querySelector("#availability-day").value),
    start_time: document.querySelector("#availability-start").value,
    end_time: document.querySelector("#availability-end").value,
  };
  try {
    await api(`/doctors/${doctorId}/availability`, { method: "POST", body: JSON.stringify(payload) });
    showNotice("Weekly working hours saved.");
    await loadDoctors();
  } catch (error) {
    showNotice(error.message, true);
  }
});

document.querySelector("#blocked-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const doctorId = currentUser.role === "doctor" ? currentUser.id : Number(document.querySelector("#profile-user-id").value);
  if (!doctorId) return showNotice("For admin setup, enter the doctor's user ID above first.", true);
  const startsAt = new Date(document.querySelector("#blocked-start").value);
  const endsAt = new Date(document.querySelector("#blocked-end").value);
  if (Number.isNaN(startsAt.getTime()) || Number.isNaN(endsAt.getTime()) || endsAt <= startsAt) {
    return showNotice("Choose a valid time range; the end must be after the start.", true);
  }
  const payload = {
    starts_at: startsAt.toISOString(),
    ends_at: endsAt.toISOString(),
    reason: document.querySelector("#blocked-reason").value.trim() || null,
  };
  try {
    await api(`/doctors/${doctorId}/blocked-periods`, { method: "POST", body: JSON.stringify(payload) });
    showNotice("Doctor time off saved.");
    event.target.reset();
    await loadDoctors();
  } catch (error) {
    showNotice(error.message, true);
  }
});

document.querySelector("#blocked-start").addEventListener("change", (event) => {
  document.querySelector("#blocked-end").min = event.target.value;
});

document.querySelector("#profile-user-id").addEventListener("change", (event) => {
  const day = document.querySelector("#availability-day").value;
  document.querySelector("#availability-form").dataset.doctorId = event.target.value;
  document.querySelector("#blocked-form").dataset.doctorId = event.target.value;
  document.querySelector("#profile-user-id").setAttribute("aria-label", `Doctor user ID, selected weekday ${day}`);
});

if (accessToken) {
  enterDashboard().catch(() => signOut(false));
}
