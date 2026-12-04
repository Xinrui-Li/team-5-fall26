// "Show my public profile for similar events" needs profile sharing, so it is
// unticked and greyed out while sharing is off (#249). The server applies the
// same rule when the form is saved.
document.addEventListener("DOMContentLoaded", function () {
    const sharing = document.getElementById("id_share_profile_with_attendees");
    const similar = document.getElementById("id_discoverable_for_similar_events");
    if (!sharing || !similar) return;

    function sync() {
        if (!sharing.checked) similar.checked = false;
        similar.disabled = !sharing.checked;
        const option = similar.closest(".privacy-option");
        if (option) option.classList.toggle("is-disabled", !sharing.checked);
    }

    sharing.addEventListener("change", sync);
    sync();
});
