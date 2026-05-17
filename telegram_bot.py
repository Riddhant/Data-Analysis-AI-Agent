import os
import logging
import pandas as pd
from datetime import datetime
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import (
    ApplicationBuilder, MessageHandler,
    CommandHandler, filters, ContextTypes
)

load_dotenv()

logging.basicConfig(
    format="%(asctime)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

TOKEN      = os.getenv("TELEGRAM_BOT_TOKEN")
OUTPUT_DIR = os.getenv("OUTPUT_DIR", "outputs")
os.makedirs(OUTPUT_DIR, exist_ok=True)


def clean_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    df.dropna(how="all", inplace=True)
    df.dropna(axis=1, how="all", inplace=True)
    for col in df.select_dtypes(include="object").columns:
        df[col] = df[col].astype(str).str.strip()
    df.reset_index(drop=True, inplace=True)
    return df


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 Hello! Send me any CSV or Excel file and I'll clean it "
        "and load it into your analytics dashboard."
    )


async def handle_file(update: Update, context: ContextTypes.DEFAULT_TYPE):
    doc = update.message.document
    tmp_path = None

    if doc is None:
        await update.message.reply_text("⚠️ Please send a file, not a message.")
        return

    fname = doc.file_name
    fname_lower = fname.lower()
    logging.info(f"Received file: {fname}")

    if not (fname_lower.endswith(".csv") or fname_lower.endswith(".xlsx") or fname_lower.endswith(".xls")):
        await update.message.reply_text("❌ Only CSV and Excel files (.csv, .xlsx, .xls) are supported.")
        return

    await update.message.reply_text("⏳ Downloading and cleaning your file...")

    try:
        # Download
        file     = await context.bot.get_file(doc.file_id)
        tmp_path = f"tmp_{fname}"
        await file.download_to_drive(tmp_path)
        logging.info(f"Downloaded to {tmp_path}")

        # Read with encoding fallback
        if fname_lower.endswith(".csv"):
            try:
                df = pd.read_csv(tmp_path, encoding="utf-8", on_bad_lines="skip")
            except UnicodeDecodeError:
                df = pd.read_csv(tmp_path, encoding="latin-1", on_bad_lines="skip")
        else:
            df = pd.read_excel(tmp_path)

        logging.info(f"Loaded dataframe: {df.shape}")

        # Clean
        df = clean_dataframe(df)

        # Save
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_path  = os.path.join(OUTPUT_DIR, f"cleaned_{timestamp}.csv")
        df.to_csv(out_path, index=False)
        logging.info(f"Saved to {out_path}")

        # Cleanup temp
        os.remove(tmp_path)

        # Reply with dashboard link
        await update.message.reply_text(
            f"✅ Done! `{fname}` cleaned successfully.\n\n"
            f"📋 Rows: {len(df):,}  |  📊 Columns: {len(df.columns)}\n\n"
            f"🔗 Open your dashboard:\n"
            f"👉 http://localhost:8501\n\n"
            f"Refresh in a few seconds!",
        )

    except Exception as e:
        logging.error(f"Error processing file: {e}", exc_info=True)
        await update.message.reply_text(
            f"❌ Error processing file:\n`{str(e)}`",
            parse_mode="Markdown"
        )
        if tmp_path and os.path.exists(tmp_path):
            os.remove(tmp_path)


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📂 Send me a CSV or Excel file to get started!"
    )


if __name__ == "__main__":
    if not TOKEN:
        raise ValueError("TELEGRAM_BOT_TOKEN not found in .env file!")

    logging.info("Starting bot...")
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.Document.ALL, handle_file))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    logging.info("Bot is polling...")
    app.run_polling()