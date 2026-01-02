"""
Email processor service - Parse and process bank email notifications
"""

import re
from typing import Dict, Optional
from datetime import datetime
from decimal import Decimal


class EmailProcessor:
    """Service for processing bank transaction emails"""

    # Bank-specific regex patterns
    BANK_PATTERNS = {
        "HDFC": {
            "amount": r"(?:Rs\.?|INR)\s*([0-9,]+\.?\d*)",
            "merchant": r"at\s+([A-Z0-9\s\-\.]+)",
            "card_last4": r"XX(\d{4})",
            "transaction_type": r"(debited|credited|spent)",
            "date": r"on\s+(\d{2}-\d{2}-\d{4})",
        },
        "ICICI": {
            "amount": r"(?:Rs\.?|INR)\s*([0-9,]+\.?\d*)",
            "merchant": r"at\s+([A-Z0-9\s\-\.]+)",
            "card_last4": r"ending\s+(\d{4})",
            "transaction_type": r"(debited|credited)",
            "date": r"on\s+(\d{2}/\d{2}/\d{4})",
        },
        "AXIS": {
            "amount": r"(?:Rs\.?|INR)\s*([0-9,]+\.?\d*)",
            "merchant": r"at\s+([A-Z0-9\s\-\.]+)",
            "card_last4": r"Card\s+ending\s+(\d{4})",
            "transaction_type": r"(debited|credited)",
            "date": r"on\s+(\d{2}-[A-Z]{3}-\d{4})",
        },
    }

    @staticmethod
    def detect_bank(email_body: str, sender: str) -> Optional[str]:
        """
        Detect bank from email content or sender
        """
        sender_lower = sender.lower()

        if "hdfc" in sender_lower or "hdfcbank" in sender_lower:
            return "HDFC"
        elif "icici" in sender_lower or "icicibank" in sender_lower:
            return "ICICI"
        elif "axis" in sender_lower or "axisbank" in sender_lower:
            return "AXIS"
        elif "sbi" in sender_lower or "statebank" in sender_lower:
            return "SBI"

        # Check email body
        if "hdfc" in email_body.lower():
            return "HDFC"
        elif "icici" in email_body.lower():
            return "ICICI"
        elif "axis" in email_body.lower():
            return "AXIS"

        return None

    @staticmethod
    def parse_transaction(email_body: str, sender: str) -> Dict:
        """
        Parse transaction details from email
        Returns dict with: amount, merchant, card_last4, transaction_type, date, confidence
        """
        bank = EmailProcessor.detect_bank(email_body, sender)

        if not bank or bank not in EmailProcessor.BANK_PATTERNS:
            return {
                "success": False,
                "confidence": 0,
                "error": "Bank not recognized or patterns not available",
            }

        patterns = EmailProcessor.BANK_PATTERNS[bank]
        result = {
            "success": True,
            "bank": bank,
            "confidence": 0,
            "raw_email": email_body,
        }

        # Extract amount
        amount_match = re.search(patterns["amount"], email_body, re.IGNORECASE)
        if amount_match:
            amount_str = amount_match.group(1).replace(",", "")
            result["amount"] = Decimal(amount_str)
            result["confidence"] += 30

        # Extract merchant
        merchant_match = re.search(patterns["merchant"], email_body, re.IGNORECASE)
        if merchant_match:
            result["merchant"] = merchant_match.group(1).strip()
            result["confidence"] += 25
        else:
            result["merchant"] = "Unknown Merchant"

        # Extract card last 4 digits
        card_match = re.search(patterns["card_last4"], email_body, re.IGNORECASE)
        if card_match:
            result["card_last4"] = card_match.group(1)
            result["confidence"] += 20

        # Extract transaction type
        type_match = re.search(patterns["transaction_type"], email_body, re.IGNORECASE)
        if type_match:
            type_text = type_match.group(1).lower()
            result["transaction_type"] = (
                "debit" if "debit" in type_text or "spent" in type_text else "credit"
            )
            result["confidence"] += 15
        else:
            result["transaction_type"] = "debit"  # Default

        # Extract date
        date_match = re.search(patterns["date"], email_body, re.IGNORECASE)
        if date_match:
            date_str = date_match.group(1)
            result["date_string"] = date_str
            result["confidence"] += 10

            # Parse date string to datetime
            from dateutil import parser as date_parser

            try:
                transaction_date = date_parser.parse(date_str)
                result["transaction_date"] = transaction_date
            except:
                # If parsing fails, use current date
                result["transaction_date"] = datetime.utcnow()

        return result

    @staticmethod
    def categorize_transaction(merchant: str, amount: Decimal) -> str:
        """
        Auto-categorize transaction based on merchant name and amount
        Simple rule-based categorization (can be enhanced with ML later)
        """
        merchant_lower = merchant.lower()

        # Food & Dining
        food_keywords = [
            "restaurant",
            "cafe",
            "swiggy",
            "zomato",
            "food",
            "mcdonald",
            "starbucks",
            "domino",
        ]
        if any(kw in merchant_lower for kw in food_keywords):
            return "Food"

        # Entertainment
        entertainment_keywords = [
            "netflix",
            "prime",
            "hotstar",
            "spotify",
            "movie",
            "cinema",
            "bookmyshow",
        ]
        if any(kw in merchant_lower for kw in entertainment_keywords):
            return "Entertainment"

        # Shopping
        shopping_keywords = ["amazon", "flipkart", "myntra", "ajio", "mall", "store"]
        if any(kw in merchant_lower for kw in shopping_keywords):
            return "Shopping"

        # Utilities
        utility_keywords = [
            "electricity",
            "water",
            "gas",
            "mobile",
            "recharge",
            "bill",
            "airtel",
            "jio",
        ]
        if any(kw in merchant_lower for kw in utility_keywords):
            return "Utilities"

        # Transport
        transport_keywords = ["uber", "ola", "petrol", "diesel", "fuel", "metro", "bus"]
        if any(kw in merchant_lower for kw in transport_keywords):
            return "Transport"

        # Default
        return "Other"
