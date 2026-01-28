import logging
import json
import os
import requests
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ConversationHandler, CallbackQueryHandler, ContextTypes

# Enable logging to see errors
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

# --- CONFIGURATION ---
# Replace 'YOUR_BOT_TOKEN' with the token you got from BotFather
BOT_TOKEN = '8140290694:AAGs6BrnihAZoFhPXwaonk8xT6a4iuBtBSo' 
CHANNEL_USERNAME = 'anonymoushackers01'  # The channel users must join
ADMIN_TELEGRAM_LINK = 't.me/White_Wolf_420' # Link for buying credits
API_URL = 'http://141.98.154.37/backend/new.php' # The API to fetch data from
DATA_FILE = 'data.json'

# --- CONVERSATION STATES ---
# For User Login
USER_LOGIN, USER_PASSWORD = range(2)
# For Search
SEARCH_QUERY = range(1)
# For Admin Login
ADMIN_LOGIN, ADMIN_PASSWORD = range(2)
# For Admin Add User
ADD_USER_USERNAME, ADD_USER_PASSWORD = range(2)
# For Admin Manage Credits
MANAGE_CREDITS_USER, MANAGE_CREDITS_ACTION, MANAGE_CREDITS_AMOUNT = range(3)
# For Admin Update Price List
UPDATE_PRICE_LIST = range(1)


# --- HELPER FUNCTIONS ---
def load_data():
    """Loads data from the JSON file."""
    try:
        with open(DATA_FILE, 'r') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        # Return a default structure if file is not found or is empty/corrupt
        return {"users": {}, "admin": {}, "price_list": []}

def save_data(data):
    """Saves data to the JSON file."""
    with open(DATA_FILE, 'w') as f:
        json.dump(data, f, indent=4)

async def is_user_in_channel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """Checks if a user is a member of the required channel."""
    try:
        user_id = update.effective_user.id
        member = await context.bot.get_chat_member(chat_id=f"@{CHANNEL_USERNAME}", user_id=user_id)
        return member.status in ['member', 'administrator', 'creator']
    except Exception as e:
        logger.error(f"Error checking channel membership: {e}")
        # If bot is not an admin in the channel, it can't check. Assume true for now.
        # For production, make the bot an admin in the channel.
        return True 

# --- BOT COMMANDS & HANDLERS ---

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handles the /start command."""
    # Clear any previous conversation state
    if 'conversation_state' in context.user_data:
        del context.user_data['conversation_state']

    if not await is_user_in_channel(update, context):
        join_button = InlineKeyboardButton("Join Our Channel", url=f"https://t.me/{CHANNEL_USERNAME}")
        keyboard = InlineKeyboardMarkup([[join_button]])
        await update.message.reply_text(
            "👋 Welcome to Leaked Hub Bot!\n\n"
            "You must join our channel to use this bot.\n"
            "Please join and then click /start again.",
            reply_markup=keyboard
        )
        return

    # Main menu keyboard
    keyboard = [
        [KeyboardButton("👤 User Login")],
        [KeyboardButton("🔐 Admin Login")]
    ]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True, one_time_keyboard=True)
    await update.message.reply_text("Welcome back! Choose an option below:", reply_markup=reply_markup)

# --- USER LOGIN FLOW ---
async def user_login_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Starts the user login conversation."""
    await update.message.reply_text("Please enter your username:")
    return USER_LOGIN

async def user_username(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Stores username and asks for password."""
    context.user_data['username'] = update.message.text
    await update.message.reply_text("Now, enter your password:")
    return USER_PASSWORD

async def user_password(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Validates credentials and shows user dashboard."""
    username = context.user_data['username']
    password = update.message.text
    data = load_data()

    if username in data['users'] and data['users'][username]['password'] == password:
        # Login successful
        context.user_data['logged_in_user'] = username
        credits = data['users'][username]['credits']
        
        keyboard = [
            [KeyboardButton("🔍 Search"), KeyboardButton("💰 Buy Credits")],
            [KeyboardButton("🚪 Logout")]
        ]
        reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
        
        await update.message.reply_text(
            f"✅ Login successful!\n\n"
            f"Welcome, {username}!\n"
            f"Your Credits: {credits}",
            reply_markup=reply_markup
        )
        return ConversationHandler.END
    else:
        # Login failed
        await update.message.reply_text("❌ Invalid username or password. Please try again.")
        return ConversationHandler.END

# --- USER DASHBOARD ACTIONS ---
async def user_dashboard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handles actions from the user dashboard."""
    if 'logged_in_user' not in context.user_data:
        await update.message.reply_text("You are not logged in. Please use /start to login again.")
        return

    action = update.message.text
    username = context.user_data['logged_in_user']

    if action == "🔍 Search":
        await update.message.reply_text("Enter the search term:")
        return SEARCH_QUERY
    elif action == "💰 Buy Credits":
        data = load_data()
        price_list_text = "\n".join(data['price_list'])
        contact_button = InlineKeyboardButton("Contact Admin to Buy", url=f"https://{ADMIN_TELEGRAM_LINK}")
        keyboard = InlineKeyboardMarkup([[contact_button]])
        await update.message.reply_text(
            f"💳 **Price List:**\n\n{price_list_text}\n\n"
            "Click the button below to contact an admin to purchase credits.",
            reply_markup=keyboard,
            parse_mode='Markdown'
        )
    elif action == "🚪 Logout":
        del context.user_data['logged_in_user']
        await start(update, context) # Send them back to the main menu

async def handle_search(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Performs the search, deducts a credit, and sends the result."""
    username = context.user_data['logged_in_user']
    query = update.message.text
    
    data = load_data()
    
    # Check credits
    if data['users'][username]['credits'] <= 0:
        await update.message.reply_text("❌ You have no credits left. Please buy more to continue searching.")
        return ConversationHandler.END

    # Deduct credit
    data['users'][username]['credits'] -= 1
    save_data(data)
    
    await update.message.reply_text("🔍 Searching... (1 credit deducted)")
    
    try:
        # Make the API request. IMPORTANT: Adjust the 'params' if your API uses a different parameter name.
        response = requests.get(API_URL, params={'search': query}, timeout=10)
        response.raise_for_status() # Raise an exception for bad status codes (4xx or 5xx)
        
        results = response.text
        
        # Save results to a temporary file
        file_path = f"search_results_{username}_{query}.txt"
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(f"Search Results for: '{query}'\n")
            f.write("="*30 + "\n\n")
            f.write(results)
            
        # Send the file
        await context.bot.send_document(chat_id=update.effective_chat.id, document=open(file_path, 'rb'))
        
        # Clean up the temporary file
        os.remove(file_path)
        
    except requests.exceptions.RequestException as e:
        logger.error(f"API request failed: {e}")
        await update.message.reply_text("❌ Sorry, the search service is currently unavailable. Please try again later.")
    except Exception as e:
        logger.error(f"An error occurred during search: {e}")
        await update.message.reply_text("❌ An unexpected error occurred.")

    return ConversationHandler.END


# --- ADMIN LOGIN FLOW ---
async def admin_login_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Starts the admin login conversation."""
    await update.message.reply_text("Enter admin username:")
    return ADMIN_LOGIN

async def admin_username(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Stores admin username and asks for password."""
    context.user_data['admin_username'] = update.message.text
    await update.message.reply_text("Enter admin password:")
    return ADMIN_PASSWORD

async def admin_password(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Validates admin credentials and shows admin dashboard."""
    username = context.user_data['admin_username']
    password = update.message.text
    data = load_data()

    if username == data['admin']['username'] and password == data['admin']['password']:
        # Login successful
        context.user_data['admin_logged_in'] = True
        
        keyboard = [
            [KeyboardButton("➕ Add User"), KeyboardButton("💳 Manage Credits")],
            [KeyboardButton("👥 View Users"), KeyboardButton("📝 Update Price List")],
            [KeyboardButton("🚪 Admin Logout")]
        ]
        reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
        
        await update.message.reply_text(
            "✅ Admin Login successful!\n\nWelcome to the Admin Panel.",
            reply_markup=reply_markup
        )
        return ConversationHandler.END
    else:
        # Login failed
        await update.message.reply_text("❌ Invalid admin credentials.")
        return ConversationHandler.END

# --- ADMIN DASHBOARD ACTIONS ---
async def admin_dashboard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handles actions from the admin dashboard."""
    if not context.user_data.get('admin_logged_in'):
        await update.message.reply_text("Admin access denied. Please use /start and login.")
        return

    action = update.message.text
    
    if action == "➕ Add User":
        await update.message.reply_text("Enter the new username:")
        return ADD_USER_USERNAME
    elif action == "💳 Manage Credits":
        await update.message.reply_text("Enter the username of the user you want to modify:")
        return MANAGE_CREDITS_USER
    elif action == "👥 View Users":
        data = load_data()
        if not data['users']:
            await update.message.reply_text("There are no users in the database.")
            return
            
        user_list = "👥 **User List & Credits:**\n\n"
        for username, details in data['users'].items():
            user_list += f"• `{username}`: {details['credits']} credits\n"
        
        await update.message.reply_text(user_list, parse_mode='Markdown')
    elif action == "📝 Update Price List":
        await update.message.reply_text(
            "Enter the new price list, one item per line.\n"
            "Example:\n"
            "100 Credits - $5\n"
            "250 Credits - $10"
        )
        return UPDATE_PRICE_LIST
    elif action == "🚪 Admin Logout":
        del context.user_data['admin_logged_in']
        await start(update, context) # Send back to main menu

# --- ADMIN CONVERSATION HANDLERS ---
async def add_user_username(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['new_username'] = update.message.text
    await update.message.reply_text("Enter the password for the new user:")
    return ADD_USER_PASSWORD

async def add_user_password(update: Update, context: ContextTypes.DEFAULT_TYPE):
    username = context.user_data['new_username']
    password = update.message.text
    data = load_data()

    if username in data['users']:
        await update.message.reply_text(f"❌ User '{username}' already exists.")
        return ConversationHandler.END

    data['users'][username] = {'password': password, 'credits': 0}
    save_data(data)
    await update.message.reply_text(f"✅ User '{username}' added successfully with 0 credits.")
    return ConversationHandler.END

async def manage_creds_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    username = update.message.text
    data = load_data()
    if username not in data['users']:
        await update.message.reply_text(f"❌ User '{username}' not found.")
        return ConversationHandler.END
    
    context.user_data['target_user'] = username
    keyboard = [
        [KeyboardButton("Add Credits")],
        [KeyboardButton("Subtract Credits")]
    ]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True, one_time_keyboard=True)
    await update.message.reply_text(f"User '{username}' found. Current credits: {data['users'][username]['credits']}. What do you want to do?", reply_markup=reply_markup)
    return MANAGE_CREDITS_ACTION

async def manage_creds_action(update: Update, context: ContextTypes.DEFAULT_TYPE):
    action = update.message.text.lower()
    if 'add' in action:
        context.user_data['credit_action'] = 'add'
    elif 'subtract' in action:
        context.user_data['credit_action'] = 'subtract'
    else:
        await update.message.reply_text("Invalid action. Please choose 'Add Credits' or 'Subtract Credits'.")
        return MANAGE_CREDITS_ACTION

    await update.message.reply_text("Enter the amount of credits:")
    return MANAGE_CREDITS_AMOUNT

async def manage_creds_amount(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        amount = int(update.message.text)
        if amount < 0:
            raise ValueError
    except ValueError:
        await update.message.reply_text("Invalid amount. Please enter a positive number.")
        return MANAGE_CREDITS_AMOUNT

    data = load_data()
    username = context.user_data['target_user']
    action = context.user_data['credit_action']

    if action == 'add':
        data['users'][username]['credits'] += amount
    else: # subtract
        data['users'][username]['credits'] -= amount
        if data['users'][username]['credits'] < 0:
            data['users'][username]['credits'] = 0

    save_data(data)
    await update.message.reply_text(
        f"✅ Successfully {action}ed {amount} credits for '{username}'.\n"
        f"New balance: {data['users'][username]['credits']} credits."
    )
    return ConversationHandler.END

async def update_price_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    new_list = update.message.text.strip().split('\n')
    # Filter out empty lines
    new_list = [item.strip() for item in new_list if item.strip()]
    
    if not new_list:
        await update.message.reply_text("Price list cannot be empty. Operation cancelled.")
        return ConversationHandler.END

    data = load_data()
    data['price_list'] = new_list
    save_data(data)
    
    await update.message.reply_text("✅ Price list updated successfully.")
    return ConversationHandler.END


# --- MAIN FUNCTION ---
def main():
    """Start the bot."""
    # Create the Application and pass it your bot's token.
    application = Application.builder().token(BOT_TOKEN).build()

    # --- CONVERSATION HANDLERS ---
    # User Login Conversation
    user_login_conv = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex("^👤 User Login$"), user_login_start)],
        states={
            USER_LOGIN: [MessageHandler(filters.TEXT & ~filters.COMMAND, user_username)],
            USER_PASSWORD: [MessageHandler(filters.TEXT & ~filters.COMMAND, user_password)],
        },
        fallbacks=[CommandHandler("start", start)],
    )
    
    # Admin Login Conversation
    admin_login_conv = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex("^🔐 Admin Login$"), admin_login_start)],
        states={
            ADMIN_LOGIN: [MessageHandler(filters.TEXT & ~filters.COMMAND, admin_username)],
            ADMIN_PASSWORD: [MessageHandler(filters.TEXT & ~filters.COMMAND, admin_password)],
        },
        fallbacks=[CommandHandler("start", start)],
    )

    # Search Conversation (for logged-in users)
    search_conv = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex("^🔍 Search$"), user_dashboard)],
        states={
            SEARCH_QUERY: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_search)],
        },
        fallbacks=[CommandHandler("start", start)],
    )

    # Admin Add User Conversation
    add_user_conv = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex("^➕ Add User$"), admin_dashboard)],
        states={
            ADD_USER_USERNAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_user_username)],
            ADD_USER_PASSWORD: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_user_password)],
        },
        fallbacks=[CommandHandler("start", start)],
    )

    # Admin Manage Credits Conversation
    manage_creds_conv = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex("^💳 Manage Credits$"), admin_dashboard)],
        states={
            MANAGE_CREDITS_USER: [MessageHandler(filters.TEXT & ~filters.COMMAND, manage_creds_user)],
            MANAGE_CREDITS_ACTION: [MessageHandler(filters.TEXT & ~filters.COMMAND, manage_creds_action)],
            MANAGE_CREDITS_AMOUNT: [MessageHandler(filters.TEXT & ~filters.COMMAND, manage_creds_amount)],
        },
        fallbacks=[CommandHandler("start", start)],
    )
    
    # Admin Update Price List Conversation
    update_price_conv = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex("^📝 Update Price List$"), admin_dashboard)],
        states={
            UPDATE_PRICE_LIST: [MessageHandler(filters.TEXT & ~filters.COMMAND, update_price_list)],
        },
        fallbacks=[CommandHandler("start", start)],
    )

    # --- ADD HANDLERS TO APPLICATION ---
    application.add_handler(CommandHandler("start", start))
    application.add_handler(user_login_conv)
    application.add_handler(admin_login_conv)
    application.add_handler(search_conv)
    application.add_handler(add_user_conv)
    application.add_handler(manage_creds_conv)
    application.add_handler(update_price_conv)
    
    # Handle other text messages for dashboard navigation
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, user_dashboard))
    # The admin dashboard handler needs to be added after the user one, as it's more specific
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, admin_dashboard))


    # Run the bot until the user presses Ctrl-C
    application.run_polling()

if __name__ == "__main__":
    main()