/** Entry point for login.html and register.html (inline scripts are blocked by the CSP). */
import { initLoginPage, initRegisterPage } from "../auth.js";

if (document.body.dataset.authPage === "login") {
    initLoginPage();
} else {
    initRegisterPage();
}
