from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field


# ---------- Auth ----------

class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)


class UserOut(BaseModel):
    id: int
    name: str
    email: str
    is_superuser: bool = False
    created_at: datetime

    model_config = {"from_attributes": True}


class DemoStatusResponse(BaseModel):
    enabled: bool
    email: str | None = None


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------- LLM Structured Outputs ----------

class QueryValidation(BaseModel):
    is_valid_query: bool = Field(
        description=(
            "True if the user is asking for the market price of any raw crop or "
            "farmer-yielded produce (including local/vernacular names) and a "
            "location (village, taluka, town, APMC, district, state, or country) "
            "is known directly or from chat history."
        )
    )
    reply_if_invalid: str | None = Field(
        default=None,
        description=(
            "Short, polite refusal or clarifying question when is_valid_query is False."
        ),
    )
    crop: str | None = Field(
        default=None,
        description="Normalized crop name, e.g. 'Onion', 'Potato', 'Soybean'.",
    )
    region: str | None = Field(
        default=None,
        description="Normalized requested location, e.g. 'Baramati, Maharashtra, India' or 'United States'.",
    )
    fallback_region: str | None = Field(
        default=None,
        description=(
            "Nearest major market, district, state, or national region to search "
            "if the exact minor place has sparse live listings (e.g. 'Pune District, Maharashtra, India' for 'Baramati')."
        ),
    )
    search_query: str | None = Field(
        default=None,
        description="Primary concise web search query for current market/mandi prices at the exact location.",
    )
    search_queries: list[str] = Field(
        default_factory=list,
        description=(
            "2 to 4 diverse web search queries covering: (1) exact location + APMC/mandi/market price today, "
            "(2) local/vernacular market phrasing (e.g., bazaar bhav, local crop name, wholesale/retail rate), "
            "(3) broader nearby district/state/national fallback market."
        ),
    )


class SourceItem(BaseModel):
    title: str
    url: str


class AssistantPricePayload(BaseModel):
    data_found: bool = Field(
        description=(
            "True if the provided search results contain an explicit price for the requested crop "
            "at the requested location OR at a nearby/regional fallback market."
        )
    )
    market_scope: Literal["exact", "nearby"] | None = Field(
        default=None,
        description=(
            "'exact' if the price is directly from the requested place, or 'nearby' if from "
            "a surrounding district, state, major mandi, or country market."
        ),
    )
    reply_text: str = Field(
        description="Concise, plain 1-2 sentence chatbot reply grounded strictly in the search results."
    )
    crop: str | None = None
    region: str | None = None
    price_min: float | None = None
    price_max: float | None = None
    modal_price: float | None = Field(
        default=None,
        description="Modal/average/typical price when explicitly reported in the source.",
    )
    currency: str | None = Field(default=None, description="ISO currency code, e.g. INR, USD.")
    unit: str | None = Field(default=None, description="Standard market unit, e.g. quintal, kg, lb, cwt, ton.")
    as_of_date: str | None = Field(default=None, description="Date stated in the search result, if present.")
    sources: list[SourceItem] = Field(default_factory=list)


# ---------- Chat API ----------

class SessionCreateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=120)


class MessageCreateRequest(BaseModel):
    content: str = Field(..., min_length=2, max_length=300)


class MessageOut(BaseModel):
    id: int
    session_id: int
    role: Literal["user", "assistant"]
    has_audio: bool = False
    audio_mime: str | None = None
    metadata_json: dict | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class SessionOut(BaseModel):
    id: int
    title: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class SessionDetailOut(SessionOut):
    messages: list[MessageOut] = Field(default_factory=list)


class ChatTurnResponse(BaseModel):
    session: SessionOut
    user_message: MessageOut
    assistant_message: MessageOut
