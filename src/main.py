"""PersonaDock - Main Streamlit application

MVP v1.0 - Complete with Lorebook & Streaming
"""

import streamlit as st
import base64
from pathlib import Path
import sys

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from config import (
    APP_TITLE,
    APP_VERSION,
    PAGE_ICON,
    OLLAMA_BASE_URL,
    PERSONAS_DIR,
    DB_PATH,
    SETTINGS_PATH,
    ensure_data_dirs
)
from core.ollama_client import OllamaClient
from core.database import Database
from core.settings import SettingsManager
from core.exceptions import (
    OllamaConnectionError,
    OllamaAPIError,
    PersonaNotFoundError,
    ConversationNotFoundError
)
from persona.manager import PersonaManager
from persona.models import Persona
from conversation.manager import ConversationManager
from conversation.context_builder import ContextBuilder
from ui.persona_editor import render_persona_editor

# Page config
st.set_page_config(
    page_title=APP_TITLE,
    page_icon=PAGE_ICON,
    layout="wide"
)

# Ensure data directories exist
ensure_data_dirs()


def init_session_state():
    """Initialize Streamlit session state"""
    if "ollama_client" not in st.session_state:
        st.session_state.ollama_client = OllamaClient(OLLAMA_BASE_URL)

    if "persona_manager" not in st.session_state:
        st.session_state.persona_manager = PersonaManager(PERSONAS_DIR)

    if "database" not in st.session_state:
        db = Database(DB_PATH)
        db.connect()
        st.session_state.database = db

    if "conversation_manager" not in st.session_state:
        st.session_state.conversation_manager = ConversationManager(st.session_state.database)

    # Initialize settings manager
    if "settings_manager" not in st.session_state:
        st.session_state.settings_manager = SettingsManager(SETTINGS_PATH)

    if "messages" not in st.session_state:
        st.session_state.messages = []

    if "selected_model" not in st.session_state:
        st.session_state.selected_model = None

    if "selected_persona" not in st.session_state:
        st.session_state.selected_persona = None

    if "current_conversation" not in st.session_state:
        st.session_state.current_conversation = None

    if "ollama_connected" not in st.session_state:
        st.session_state.ollama_connected = False

    if "available_models" not in st.session_state:
        st.session_state.available_models = []

    if "available_personas" not in st.session_state:
        st.session_state.available_personas = []

    if "available_conversations" not in st.session_state:
        st.session_state.available_conversations = []

    # Editor state
    if "editor_persona" not in st.session_state:
        st.session_state.editor_persona = None

    if "editor_mode" not in st.session_state:
        st.session_state.editor_mode = None

    # Load saved settings on first run
    if "settings_loaded" not in st.session_state:
        load_saved_settings()
        st.session_state.settings_loaded = True


def load_saved_settings():
    """Load and apply saved user settings"""
    settings = st.session_state.settings_manager

    # Auto-test Ollama connection if enabled
    if settings.get('auto_test_connection', True):
        connected = st.session_state.ollama_client.test_connection()
        st.session_state.ollama_connected = connected

        # Auto-load models if connected
        if connected:
            try:
                models = st.session_state.ollama_client.list_models()
                st.session_state.available_models = models
            except Exception:
                pass  # Silent fail, user can manually refresh

    # Load saved model
    saved_model = settings.get('selected_model')
    if saved_model:
        st.session_state.selected_model = saved_model

    # Load personas
    try:
        personas = st.session_state.persona_manager.list_personas(include_cache=False)
        st.session_state.available_personas = personas

        # Load saved persona by ID
        saved_persona_id = settings.get('selected_persona_id')
        if saved_persona_id and personas:
            for persona in personas:
                if persona.id == saved_persona_id:
                    st.session_state.selected_persona = persona
                    # Load conversations for this persona
                    load_conversations_for_persona(persona.id)
                    break
    except Exception:
        pass  # Silent fail, user can manually refresh


def save_settings():
    """Save current settings to file"""
    settings = st.session_state.settings_manager

    # Save selected model
    if st.session_state.selected_model:
        settings.set('selected_model', st.session_state.selected_model)

    # Save selected persona ID
    if st.session_state.selected_persona:
        settings.set('selected_persona_id', st.session_state.selected_persona.id)

    # Save to file
    settings.save()


def render_sidebar():
    """Render sidebar with personas, conversations, connection, and model selection"""
    with st.sidebar:
        # Header
        st.title(f"{PAGE_ICON} {APP_TITLE}")
        st.caption(f"v{APP_VERSION} - MVP v1.0")

        st.divider()

        # === PERSONAS SECTION ===
        st.header("🎭 Persona")

        # Load personas button
        if st.button("🔄 Refresh Personas", use_container_width=True):
            try:
                personas = st.session_state.persona_manager.list_personas(include_cache=False)
                st.session_state.available_personas = personas
                if personas:
                    st.success(f"Loaded {len(personas)} persona(s)")
                else:
                    st.info("No personas found. Use templates in data/personas/templates/")
            except Exception as e:
                st.error(f"Error loading personas: {e}")

        # Persona selection
        if st.session_state.available_personas:
            personas = st.session_state.available_personas

            # Create dropdown
            persona_options = {p.get_display_name(): p for p in personas}
            persona_names = list(persona_options.keys())

            # Get current index
            current_index = 0
            if st.session_state.selected_persona:
                current_display = st.session_state.selected_persona.get_display_name()
                if current_display in persona_names:
                    current_index = persona_names.index(current_display)

            selected_name = st.selectbox(
                "Select Persona",
                persona_names,
                index=current_index,
                key="persona_selector"
            )

            # Update selected persona
            new_persona = persona_options[selected_name]

            # If persona changed, reload conversations and save
            if st.session_state.selected_persona != new_persona:
                st.session_state.selected_persona = new_persona
                load_conversations_for_persona(new_persona.id)
                save_settings()  # Save selected persona

            # Show persona info
            persona = st.session_state.selected_persona
            with st.expander("📋 Persona Details", expanded=False):
                st.write(f"**ID:** `{persona.id}`")
                st.write(f"**Type:** {persona.type}")
                if persona.model_preference:
                    st.write(f"**Preferred Model:** {persona.model_preference}")
                st.write(f"**Temperature:** {persona.temperature}")

                if persona.lorebook:
                    st.write(f"**Lorebook:** {len(persona.lorebook)} entries")

        else:
            st.info("👆 Click 'Refresh Personas' to load")

        st.divider()

        # === CONVERSATIONS SECTION ===
        st.header("💬 Conversations")

        # New conversation button
        if st.button("➕ New Conversation", use_container_width=True):
            if st.session_state.selected_persona and st.session_state.selected_model:
                create_new_conversation()
            else:
                st.error("Select persona and model first!")

        # List conversations
        if st.session_state.available_conversations:
            convs = st.session_state.available_conversations

            st.caption(f"{len(convs)} conversation(s)")

            for conv in convs[:10]:  # Limit to 10 most recent
                # Highlight current conversation
                is_current = (
                    st.session_state.current_conversation and
                    st.session_state.current_conversation.id == conv.id
                )

                button_label = f"{'▶️ ' if is_current else ''}{conv.title}"

                if st.button(button_label, key=f"conv_{conv.id}", use_container_width=True):
                    load_conversation(conv.id)

            # Show more options
            if len(convs) > 10:
                st.caption(f"+ {len(convs) - 10} more...")

        else:
            if st.session_state.selected_persona:
                st.info("No conversations yet.\nClick '➕ New Conversation'")

        st.divider()

        # === OLLAMA CONNECTION ===
        st.header("🔌 Ollama")

        if st.button("Test Connection", use_container_width=True):
            with st.spinner("Testing..."):
                connected = st.session_state.ollama_client.test_connection()
                st.session_state.ollama_connected = connected

                if connected:
                    st.success("✅ Connected")
                else:
                    st.error("❌ Not connected")

        # Connection status
        if st.session_state.ollama_connected:
            st.success("● Connected")
        else:
            st.warning("● Not connected")

        st.divider()

        # === MODEL SELECTION ===
        st.header("🤖 Model")

        if st.button("🔄 Refresh Models", use_container_width=True):
            try:
                models = st.session_state.ollama_client.list_models()
                st.session_state.available_models = models
                st.session_state.ollama_connected = True
                st.success(f"Found {len(models)} model(s)")
            except OllamaConnectionError as e:
                st.error(f"Error: {e}")
                st.session_state.ollama_connected = False

        # Model selection
        if st.session_state.available_models:
            models = st.session_state.available_models
            model_names = [m["name"] for m in models]

            current_index = 0
            if st.session_state.selected_model in model_names:
                current_index = model_names.index(st.session_state.selected_model)

            new_model = st.selectbox(
                "Select Model",
                model_names,
                index=current_index
            )

            # Save if model changed
            if new_model != st.session_state.selected_model:
                st.session_state.selected_model = new_model
                save_settings()  # Save selected model

        st.divider()

        # === DATABASE STATS ===
        with st.expander("📊 Database", expanded=False):
            if st.button("Refresh Stats"):
                pass  # Will trigger recomputation

            stats = st.session_state.database.get_stats()
            st.metric("Conversations", stats['conversations'])
            st.metric("Messages", stats['messages'])
            st.caption(f"DB Size: {stats['size_mb']:.2f} MB")

        # === SETTINGS ===
        with st.expander("⚙️ Settings", expanded=False):
            st.subheader("Communication Language")

            # Show current persona language if one is selected
            if st.session_state.selected_persona:
                persona_lang = st.session_state.selected_persona.language
                lang_labels = {
                    'auto': 'Auto-detect',
                    'en': 'English',
                    'fr': 'Français',
                    'bilingual': 'Bilingual (EN/FR)'
                }
                st.caption(f"Persona default: **{lang_labels.get(persona_lang, persona_lang)}**")

            # Language preference selector
            current_lang = st.session_state.settings_manager.get('communication_language', 'auto')
            lang_options = {
                'auto': '🌐 Auto (Use persona default)',
                'en': '🇬🇧 English only',
                'fr': '🇫🇷 Français seulement',
                'bilingual': '🌍 Bilingual (EN/FR)'
            }

            lang_index = list(lang_options.keys()).index(current_lang)

            new_lang = st.selectbox(
                "Override Language",
                options=list(lang_options.keys()),
                format_func=lambda x: lang_options[x],
                index=lang_index,
                help="Override the persona's default language"
            )

            # Save if changed
            if new_lang != current_lang:
                st.session_state.settings_manager.set('communication_language', new_lang)
                st.session_state.settings_manager.save()
                st.success(f"Language set to: {lang_options[new_lang]}")

        # === LOREBOOK DEBUG ===
        if st.session_state.get('injected_lore_debug'):
            with st.expander("📚 Injected Lorebook", expanded=False):
                lore_entries = st.session_state.injected_lore_debug
                if lore_entries:
                    st.caption(f"✅ Matched {len(lore_entries)} entries")
                    for entry in lore_entries:
                        st.markdown(f"**{entry['title']}**")
                        st.caption(f"Priority: {entry['priority']} • ~{entry['tokens']} tokens")
                        st.caption(f"Keywords: {', '.join(entry['keywords'])}")
                        st.divider()
                else:
                    st.caption("ℹ️ No lorebook entries matched")

        # === ACTIVE CONVERSATION CONFIG ===
        if st.session_state.current_conversation:
            with st.expander("🎯 Active Configuration", expanded=False):
                conv = st.session_state.current_conversation

                # Rename conversation
                new_title = st.text_input("Rename Conversation", value=conv.title, key="rename_input")
                if st.button("🏷️ Rename"):
                    try:
                        st.session_state.conversation_manager.update_conversation(
                            conversation_id=conv.id,
                            title=new_title
                        )
                        st.session_state.current_conversation.title = new_title
                        load_conversations_for_persona(conv.persona_id)
                        st.success("Renamed!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error: {e}")

                # Delete conversation
                if st.button("🗑️ Delete Conversation", type="secondary"):
                    try:
                        st.session_state.conversation_manager.delete_conversation(conv.id)
                        st.session_state.current_conversation = None
                        st.session_state.messages = []
                        load_conversations_for_persona(conv.persona_id)
                        st.success("Deleted!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error: {e}")


def load_conversations_for_persona(persona_id: str):
    """Load conversations for selected persona"""
    try:
        conversations = st.session_state.conversation_manager.list_conversations(
            persona_id=persona_id,
            archived=False,
            limit=50
        )
        st.session_state.available_conversations = conversations
    except Exception as e:
        st.error(f"Error loading conversations: {e}")
        st.session_state.available_conversations = []


def create_new_conversation():
    """Create a new conversation"""
    try:
        persona = st.session_state.selected_persona
        model = st.session_state.selected_model

        # Create conversation
        conv = st.session_state.conversation_manager.create_conversation(
            persona_id=persona.id,
            model_name=model,
            options=persona.get_inference_options()
        )

        # Set as current
        st.session_state.current_conversation = conv
        st.session_state.messages = []

        # Reload conversations list
        load_conversations_for_persona(persona.id)

        st.rerun()

    except Exception as e:
        st.error(f"Error creating conversation: {e}")


def load_conversation(conversation_id: str):
    """Load a conversation and its messages"""
    try:
        # Load conversation
        conv = st.session_state.conversation_manager.get_conversation(conversation_id)
        st.session_state.current_conversation = conv

        # Load messages
        messages = st.session_state.conversation_manager.get_messages(conversation_id)

        # Convert to dict format for display
        st.session_state.messages = [
            {"role": msg.role, "content": msg.content}
            for msg in messages
        ]

        st.rerun()

    except ConversationNotFoundError as e:
        st.error(f"Conversation not found: {e}")
    except Exception as e:
        st.error(f"Error loading conversation: {e}")


def render_chat():
    """Render main chat interface"""
    # Title
    col1, col2 = st.columns([3, 1])
    with col1:
        if st.session_state.current_conversation:
            st.title(f"💬 {st.session_state.current_conversation.title}")
        else:
            st.title("💬 Chat")

    with col2:
        # Token estimate
        if st.session_state.messages:
            token_count = ContextBuilder.estimate_token_count(st.session_state.messages)
            st.caption(f"~{token_count} tokens")

    # Check prerequisites
    if not st.session_state.ollama_connected:
        st.warning("⚠️ **Connect to Ollama first** (sidebar →)")
        st.info("1. Make sure Ollama is running: `ollama serve`\n2. Click 'Test Connection'")
        return

    if not st.session_state.selected_model:
        st.warning("⚠️ **Select a model first** (sidebar →)")
        return

    if not st.session_state.selected_persona:
        st.warning("⚠️ **Select a persona first** (sidebar →)")
        return

    if not st.session_state.current_conversation:
        st.info("📝 **Create or select a conversation** (sidebar →)\n\nClick '➕ New Conversation' to start chatting!")
        return

    # Show active configuration
    with st.expander("🎯 Active Configuration", expanded=False):
        conv = st.session_state.current_conversation
        st.write(f"**Conversation:** {conv.title}")
        st.write(f"**Persona:** {st.session_state.selected_persona.name}")
        st.write(f"**Model:** {conv.model_name}")
        st.write(f"**Messages:** {st.session_state.conversation_manager.get_message_count(conv.id)}")

        # Actions
        col1, col2 = st.columns(2)
        with col1:
            if st.button("🏷️ Rename"):
                st.session_state.show_rename_dialog = True
        with col2:
            if st.button("🗑️ Delete"):
                st.session_state.show_delete_dialog = True

    # Rename dialog
    if st.session_state.get("show_rename_dialog"):
        with st.form("rename_form"):
            new_title = st.text_input(
                "New Title",
                value=st.session_state.current_conversation.title
            )
            col1, col2 = st.columns(2)
            with col1:
                if st.form_submit_button("Save"):
                    try:
                        st.session_state.conversation_manager.update_conversation(
                            st.session_state.current_conversation.id,
                            title=new_title
                        )
                        st.session_state.current_conversation.title = new_title
                        load_conversations_for_persona(st.session_state.selected_persona.id)
                        st.session_state.show_rename_dialog = False
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error: {e}")
            with col2:
                if st.form_submit_button("Cancel"):
                    st.session_state.show_rename_dialog = False
                    st.rerun()

    # Delete dialog
    if st.session_state.get("show_delete_dialog"):
        st.warning("⚠️ **Delete this conversation?** This cannot be undone.")
        col1, col2 = st.columns(2)
        with col1:
            if st.button("🗑️ Yes, Delete"):
                try:
                    conv_id = st.session_state.current_conversation.id
                    st.session_state.conversation_manager.delete_conversation(conv_id)
                    st.session_state.current_conversation = None
                    st.session_state.messages = []
                    load_conversations_for_persona(st.session_state.selected_persona.id)
                    st.session_state.show_delete_dialog = False
                    st.rerun()
                except Exception as e:
                    st.error(f"Error: {e}")
        with col2:
            if st.button("Cancel"):
                st.session_state.show_delete_dialog = False
                st.rerun()

    # Display chat history
    for message in st.session_state.messages:
        role = message["role"]
        if role == "system":
            continue  # Don't display system messages

        with st.chat_message(role):
            st.markdown(message["content"])

            # Display attached images if present
            if "images" in message and message["images"]:
                for img_data in message["images"]:
                    if img_data.startswith("data:image"):
                        st.image(img_data, width=300)

    # Vision support: Image upload for vision-enabled models
    uploaded_images = None
    if st.session_state.selected_model:
        is_vision = st.session_state.ollama_client.is_vision_model(st.session_state.selected_model)

        if is_vision:
            st.info("📷 **Vision Mode Active** - You can upload images!")
            uploaded_images = st.file_uploader(
                "Upload images (PNG, JPG, JPEG)",
                type=["png", "jpg", "jpeg"],
                accept_multiple_files=True,
                key="image_uploader",
                help="Upload images for the model to analyze"
            )

    # Chat input
    if prompt := st.chat_input("Type a message..."):
        persona = st.session_state.selected_persona
        conv = st.session_state.current_conversation

        # Process uploaded images
        image_data_list = []
        if uploaded_images:
            for uploaded_file in uploaded_images:
                try:
                    # Read and encode image
                    image_bytes = uploaded_file.read()
                    image_b64 = base64.b64encode(image_bytes).decode('utf-8')
                    image_data_list.append(image_b64)

                    # Create data URL for display
                    file_type = uploaded_file.type.split('/')[-1]
                    data_url = f"data:image/{file_type};base64,{image_b64}"
                    st.session_state.messages.append({
                        "role": "user",
                        "content": f"[Image: {uploaded_file.name}]",
                        "images": [data_url]
                    })
                except Exception as e:
                    st.error(f"Error processing image {uploaded_file.name}: {e}")
                    continue

        # Save user message to DB
        try:
            st.session_state.conversation_manager.add_message(
                conversation_id=conv.id,
                role="user",
                content=prompt
            )
        except Exception as e:
            st.error(f"Error saving message: {e}")
            return

        # Add to display
        user_msg = {"role": "user", "content": prompt}
        if image_data_list:
            # Store base64 images for Ollama API
            user_msg["images_b64"] = image_data_list
        st.session_state.messages.append(user_msg)

        with st.chat_message("user"):
            st.markdown(prompt)
            # Display uploaded images
            if uploaded_images:
                for img in uploaded_images:
                    st.image(img, width=300)

        # Build context and generate response
        try:
            # Milestone 4: Use build_messages_with_lore for lorebook injection
            is_first = len(st.session_state.messages) == 1  # Check if first message

            # Get user language preference from settings
            user_lang = st.session_state.settings_manager.get('communication_language', 'auto')

            messages_for_ollama, injected_lore = ContextBuilder.build_messages_with_lore(
                persona=persona,
                conversation_history=st.session_state.messages[:-1],  # Exclude current message
                user_message=prompt,
                is_first_message=is_first,
                user_language_preference=user_lang
            )

            # Store debug info in session state
            st.session_state.injected_lore_debug = injected_lore

            # Generate response with streaming (Milestone 5)
            with st.chat_message("assistant"):
                from config import STREAMING_ENABLED

                # Prepare images for vision models
                images_for_api = None
                if image_data_list:
                    images_for_api = image_data_list

                response_generator = st.session_state.ollama_client.chat(
                    model=conv.model_name,
                    messages=messages_for_ollama,
                    options=conv.options,
                    stream=STREAMING_ENABLED,
                    images=images_for_api
                )

                # Stream to UI with progressive display
                if STREAMING_ENABLED:
                    full_response = ""
                    response_placeholder = st.empty()

                    try:
                        for token in response_generator:
                            full_response += token
                            response_placeholder.markdown(full_response + "▌")  # Cursor effect

                        # Final display (remove cursor)
                        response_placeholder.markdown(full_response)
                        response = full_response
                    except Exception as e:
                        st.error(f"Streaming interrupted: {str(e)}")
                        response = full_response if full_response else "[Streaming error]"
                        response_placeholder.markdown(response)
                else:
                    # Non-streaming fallback
                    response = response_generator
                    st.markdown(response)

                # Save complete response to DB
                st.session_state.conversation_manager.add_message(
                    conversation_id=conv.id,
                    role="assistant",
                    content=response
                )

                # Add to display
                st.session_state.messages.append({"role": "assistant", "content": response})

        except OllamaConnectionError as e:
            st.error(f"❌ **Connection Error**\n\n{e}")
        except OllamaAPIError as e:
            st.error(f"❌ **API Error**\n\n{e}")
        except Exception as e:
            st.error(f"❌ **Unexpected Error**\n\n{e}")


def main():
    """Main application entry point"""
    init_session_state()

    # Layout: sidebar + main content with tabs
    render_sidebar()

    tab_chat, tab_editor = st.tabs(["💬 Chat", "🎨 Persona Editor"])

    with tab_chat:
        render_chat()

    with tab_editor:
        render_persona_editor()


if __name__ == "__main__":
    main()
