const form = document.getElementById("form-login");
const mensaje = document.getElementById("mensaje");
const boton = document.getElementById("entrar");

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  mensaje.textContent = "";

  const username = form.username.value.trim();
  const password = form.password.value;
  if (!username || !password) {
    mensaje.textContent = "Escribe tu usuario y tu contraseña.";
    return;
  }

  boton.disabled = true;
  boton.textContent = "Entrando...";
  try {
    const resp = await fetch("/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "same-origin",
      body: JSON.stringify({ username, password }),
    });
    if (resp.ok) {
      window.location.href = "/dashboard";
      return;
    }
    const datos = await resp.json().catch(() => ({}));
    mensaje.textContent = typeof datos.detail === "string"
      ? datos.detail
      : "Revisa los datos que escribiste.";
  } catch (err) {
    mensaje.textContent = "No se pudo conectar con el servidor.";
  }
  boton.disabled = false;
  boton.textContent = "Entrar";
  form.password.value = "";
  form.password.focus();
});
