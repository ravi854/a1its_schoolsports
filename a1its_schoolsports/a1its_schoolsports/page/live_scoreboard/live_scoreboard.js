frappe.pages["live-scoreboard"].on_page_load = function (wrapper) {
    const page = frappe.ui.make_app_page({
        parent: wrapper,
        title: __("Live Digital Scoreboard (TV / Stadium)"),
        single_column: true,
    });

    page.set_primary_action(__("Open Full-Screen Stadium Scoreboard (/scoreboard)"), () => {
        window.open("/scoreboard", "_blank");
    });

    $(wrapper).find(".layout-main-section").html(`
        <div style="background:#09171a;color:#fff;border-radius:14px;padding:24px;text-align:center;">
            <h3 style="color:#5eead4;font-weight:900;margin-top:0;">Live Digital Scoreboard Ready</h3>
            <p style="color:#cbd5e1;max-width:520px;margin:0 auto 16px auto;">
                Project live match scores, track heats, sound chimes, and house standings onto stadium LED screens, hall projectors, or parent phones.
            </p>
            <a href="/scoreboard" target="_blank" class="btn btn-lg btn-success" style="font-weight:800;">
                &#127942; Launch Full-Screen Scoreboard (/scoreboard) &rarr;
            </a>
        </div>
    `);

    window.open("/scoreboard", "_blank");
};
