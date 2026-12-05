(function () {
    "use strict";

    // Already logged in? Skip straight to chat.
    App.redirectIfLoggedIn("chat.html");

    const loginView = document.getElementById("login-view");
    const signupView = document.getElementById("signup-view");
    const loginForm = document.getElementById("login-form");
    const signupForm = document.getElementById("signup-form");
    const loginError = document.getElementById("login-error");
    const signupError = document.getElementById("signup-error");
    const signupSuccess = document.getElementById("signup-success");

    document.getElementById("show-signup").addEventListener("click", (e) => {
        e.preventDefault();
        loginView.classList.add("hidden");
        signupView.classList.remove("hidden");
    });

    document.getElementById("show-login").addEventListener("click", (e) => {
        e.preventDefault();
        signupView.classList.add("hidden");
        loginView.classList.remove("hidden");
    });

    loginForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        App.hideBanner(loginError);

        const email = document.getElementById("login-email").value.trim();
        const password = document.getElementById("login-password").value;

        const submitBtn = loginForm.querySelector("button[type=submit]");
        submitBtn.disabled = true;
        try {
            await App.pb.collection("users").authWithPassword(email, password);
            // Ensure the auth store holds the full user record (custom fields included).
            try {
                await App.pb.collection("users").authRefresh();
            } catch (_err) {
                // authWithPassword already stored a record; refresh is best-effort.
            }
            window.location.href = "chat.html";
        } catch (err) {
            App.showBanner(loginError, "Login failed: " + App.errorMessage(err));
        } finally {
            submitBtn.disabled = false;
        }
    });

    signupForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        App.hideBanner(signupError);
        App.hideBanner(signupSuccess);

        const fullname = document.getElementById("signup-fullname").value.trim();
        const email = document.getElementById("signup-email").value.trim();
        const password = document.getElementById("signup-password").value;
        const passwordConfirm = document.getElementById("signup-password-confirm").value;

        if (password !== passwordConfirm) {
            App.showBanner(signupError, "Password and confirmation do not match.");
            return;
        }

        const submitBtn = signupForm.querySelector("button[type=submit]");
        submitBtn.disabled = true;
        try {
            await App.pb.collection("users").create({
                fullname: fullname,
                email: email,
                password: password,
                passwordConfirm: passwordConfirm,
                emailVisibility: true,
            });
            App.showBanner(signupSuccess, "Account created. You can log in now.");
            signupForm.reset();
            setTimeout(() => {
                signupView.classList.add("hidden");
                loginView.classList.remove("hidden");
                document.getElementById("login-email").value = email;
            }, 900);
        } catch (err) {
            App.showBanner(signupError, "Sign up failed: " + App.errorMessage(err));
        } finally {
            submitBtn.disabled = false;
        }
    });
})();
