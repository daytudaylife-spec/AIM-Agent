"""Telegram Recipients page — manage approved chat IDs."""
import streamlit as st

from config import TELEGRAM_BOT_TOKEN
from core.notifications import (
    TelegramNotifier,
    add_recipient,
    load_recipients,
    remove_recipient,
    toggle_recipient,
)
from core.ui_components import empty_state, page_header, section_divider, section_header


def render(push_notification):
    """Render the responsive Telegram Recipients page."""
    page_header(
        "📱 Notification Recipients",
        "Approved Telegram Chat IDs receive autonomous scan alerts and trade updates",
    )

    recipients = load_recipients()

    with st.form("add_recipient_form"):
        col1, col2 = st.columns(2)
        with col1:
            chat_id = st.text_input("Telegram Chat ID (get via @userinfobot)")
        with col2:
            name = st.text_input("Display Name")
        if st.form_submit_button("Add Recipient", type="primary", width="stretch"):
            if chat_id:
                ok, msg = add_recipient(chat_id.strip(), name.strip())
                if ok:
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

    section_divider()
    section_header("Approved Recipients")
    if recipients:
        for r in recipients:
            col1, col2, col3, col4 = st.columns([3, 1.5, 1, 1])
            with col1:
                st.write(f"**{r.get('name', 'Unknown')}** (`{r.get('chat_id')}`)")
            with col2:
                st.write("🟢 Active" if r.get("active", True) else "⚪ Inactive")
            with col3:
                if st.button(
                    "Pause" if r.get("active", True) else "Activate",
                    key=f"tog_{r.get('chat_id')}",
                    width="stretch",
                ):
                    toggle_recipient(r.get("chat_id"), not r.get("active", True))
                    st.rerun()
            with col4:
                if st.button("Remove", key=f"rem_rec_{r.get('chat_id')}", width="stretch"):
                    remove_recipient(r.get("chat_id"))
                    st.rerun()
    else:
        empty_state("📱", "No recipients added yet.")

    section_divider()
    section_header("Test Notification")
    if st.button("Send Test Message to All Active Recipients", type="primary", width="stretch"):
        notifier = TelegramNotifier(TELEGRAM_BOT_TOKEN)
        if not TELEGRAM_BOT_TOKEN:
            st.error(
                "❌ **Telegram Bot Token not configured!**\n\n"
                "- **Streamlit Cloud**: App Settings → Secrets → `TELEGRAM_BOT_TOKEN`\n"
                "- **Local**: Add `TELEGRAM_BOT_TOKEN=your_token` to `.env`"
            )
        else:
            results = notifier.send_to_all("🧪 Test message from AIM-Agent. Setup successful!")
            if not results:
                st.info("No active recipients to send to.")
            for res in results:
                if res["success"]:
                    st.success(f"✅ Sent to {res['name']}")
                else:
                    st.error(f"❌ Failed to {res['name']}: {res['message']}")
