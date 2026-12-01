// Close the "Add to calendar" menu after a choice, an outside click, or Escape.
document.addEventListener("click", function (event) {
    const choseOption = event.target.closest(".calendar-menu-options a");
    document.querySelectorAll(".calendar-menu[open]").forEach(function (menu) {
        if (choseOption || !menu.contains(event.target)) menu.open = false;
    });
});

document.addEventListener("keydown", function (event) {
    if (event.key !== "Escape") return;
    const menu = event.target.closest(".calendar-menu[open]");
    if (menu) {
        menu.open = false;
        menu.querySelector("summary").focus();
        event.preventDefault();
    }
});

// Keep the open menu inside the screen. On a phone the button sits in the
// middle of the page, so a menu that starts at its left edge ran past the
// right side of the screen and cut off the download link (#235).
const MENU_MARGIN = 8;

function fitCalendarMenu(menu) {
    const options = menu.querySelector(".calendar-menu-options");
    if (!options) return;
    options.style.left = "";
    if (!menu.open) return;
    const box = options.getBoundingClientRect();
    const screenWidth = document.documentElement.clientWidth;
    let shift = 0;
    if (box.right > screenWidth - MENU_MARGIN) {
        shift = screenWidth - MENU_MARGIN - box.right;
    }
    if (box.left + shift < MENU_MARGIN) {
        shift = MENU_MARGIN - box.left;
    }
    if (shift) options.style.left = shift + "px";
}

document.addEventListener(
    "toggle",
    function (event) {
        if (event.target.matches && event.target.matches(".calendar-menu")) {
            fitCalendarMenu(event.target);
        }
    },
    true
);

window.addEventListener("resize", function () {
    document.querySelectorAll(".calendar-menu[open]").forEach(fitCalendarMenu);
});
