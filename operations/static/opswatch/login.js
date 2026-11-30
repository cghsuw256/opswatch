const loginForm = document.getElementById("login-form");
const loginError = document.getElementById("login-error");
const loginButton = loginForm.querySelector('button[type="submit"]');

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  loginError.hidden = true;
  loginButton.disabled = true;

  try {
    const response = await fetch(loginForm.action, {
      method: "POST",
      body: new URLSearchParams(new FormData(loginForm)),
    });
    const data = await response.json();
    if (response.ok) {
      window.location.assign(data.redirect_url);
    } else {
      loginError.textContent = data.message;
      loginError.hidden = false;
    }
  } catch {
    loginError.textContent = "로그인 요청을 처리하지 못했습니다. 새로고침 후 다시 시도하세요.";
    loginError.hidden = false;
  } finally {
    loginButton.disabled = false;
  }
});
