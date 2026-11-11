import re
from datetime import date, datetime
from typing import Optional, Literal, Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class UserCreate(BaseModel):
    email: str
    password: str = Field(min_length=8)

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        v = v.strip().lower()
        if not EMAIL_REGEX.match(v):
            raise ValueError("Geçerli bir e-posta adresi giriniz")
        return v


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    created_at: datetime


class UserUpdate(BaseModel):
    email: Optional[str] = None
    password: Optional[str] = Field(default=None, min_length=8)

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            v = v.strip().lower()
            if not EMAIL_REGEX.match(v):
                raise ValueError("Geçerli bir e-posta adresi giriniz")
        return v


class AccountDeleteRequest(BaseModel):
    password: str


class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: str


class LogoutRequest(BaseModel):
    refresh_token: str


class MessageOut(BaseModel):
    detail: str


TransactionType = Literal["expense", "income"]


class TransactionCreate(BaseModel):
    amount: float = Field(gt=0)
    type: TransactionType
    category: Optional[str] = Field(default=None, max_length=100)
    note: Optional[str] = Field(default=None, max_length=1000)
    occurred_on: Optional[date] = None
    credit_card_id: Optional[int] = None
    installment_plan_id: Optional[int] = None


class TransactionUpdate(BaseModel):
    amount: Optional[float] = Field(default=None, gt=0)
    type: Optional[TransactionType] = None
    category: Optional[str] = Field(default=None, max_length=100)
    note: Optional[str] = Field(default=None, max_length=1000)
    occurred_on: Optional[date] = None
    credit_card_id: Optional[int] = None
    installment_plan_id: Optional[int] = None


class TransactionDuplicate(BaseModel):
    occurred_on: Optional[date] = None
    note: Optional[str] = Field(default=None, max_length=1000)


class TransactionBatchDelete(BaseModel):
    transaction_ids: list[int] = Field(min_length=1)


class TransactionBatchDeleteOut(BaseModel):
    deleted_count: int


class TransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    amount: float
    type: TransactionType
    category: Optional[str] = None
    note: Optional[str] = None
    occurred_on: date
    created_at: datetime
    recurring_transaction_id: Optional[int] = None
    credit_card_id: Optional[int] = None
    installment_plan_id: Optional[int] = None


class TransactionImportResult(BaseModel):
    created: int
    skipped: int
    errors: list[str]


BillingCycle = Literal["weekly", "monthly", "yearly"]


class RecurringTransactionCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    amount: float = Field(gt=0)
    type: TransactionType
    frequency: BillingCycle = "monthly"
    next_due_date: date
    category: Optional[str] = Field(default=None, max_length=100)
    note: Optional[str] = Field(default=None, max_length=1000)


class RecurringTransactionUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    amount: Optional[float] = Field(default=None, gt=0)
    type: Optional[TransactionType] = None
    frequency: Optional[BillingCycle] = None
    next_due_date: Optional[date] = None
    category: Optional[str] = Field(default=None, max_length=100)
    note: Optional[str] = Field(default=None, max_length=1000)
    is_active: Optional[bool] = None


class RecurringTransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    amount: float
    type: TransactionType
    frequency: BillingCycle
    next_due_date: date
    category: Optional[str] = None
    note: Optional[str] = None
    is_active: bool
    created_at: datetime


class RecurringProcessResult(BaseModel):
    created: int


class SubscriptionCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    amount: float = Field(gt=0)
    billing_cycle: BillingCycle = "monthly"
    next_due_date: date
    category: Optional[str] = Field(default=None, max_length=100)
    note: Optional[str] = Field(default=None, max_length=1000)


class SubscriptionUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    amount: Optional[float] = Field(default=None, gt=0)
    billing_cycle: Optional[BillingCycle] = None
    next_due_date: Optional[date] = None
    category: Optional[str] = Field(default=None, max_length=100)
    note: Optional[str] = Field(default=None, max_length=1000)
    is_active: Optional[bool] = None


class SubscriptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    amount: float
    billing_cycle: BillingCycle
    next_due_date: date
    category: Optional[str] = None
    note: Optional[str] = None
    is_active: bool
    last_paid_date: Optional[date] = None
    created_at: datetime
    is_paid_this_cycle: bool


class SubscriptionPayOut(BaseModel):
    subscription: SubscriptionOut
    transaction: TransactionOut


class SubscriptionUpcomingItem(BaseModel):
    id: int
    name: str
    amount: float
    billing_cycle: BillingCycle
    next_due_date: date
    category: Optional[str] = None


class SubscriptionCategoryBreakdown(BaseModel):
    category: str
    monthly_amount: float
    count: int


class SubscriptionSummaryOut(BaseModel):
    active_count: int
    inactive_count: int
    total_count: int
    monthly_commitment: float
    yearly_commitment: float
    renewals_next_30_days: int
    next_renewal: Optional[SubscriptionUpcomingItem] = None
    by_category: list[SubscriptionCategoryBreakdown]


class OverviewOut(BaseModel):
    month_income: float
    month_expense: float
    net_balance: float
    monthly_subscription_cost: float
    upcoming_subscriptions: int
    budgets_over_limit: int


CategoryType = Literal["expense", "income", "both"]


class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    type: CategoryType = "both"


class CategoryUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    type: Optional[CategoryType] = None


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    type: CategoryType
    created_at: datetime


class CategoryMerge(BaseModel):
    source_category: str = Field(min_length=1, max_length=100)
    target_category: str = Field(min_length=1, max_length=100)


class CategoryMergeOut(BaseModel):
    source_category: str
    target_category: str
    updated_transactions: int
    updated_subscriptions: int
    updated_recurring: int


class CategoryBreakdownItem(BaseModel):
    category: str
    amount: float


class MonthlyTrendItem(BaseModel):
    month: str  # "YYYY-MM"
    income: float
    expense: float


class ReportSummaryOut(BaseModel):
    month: str
    total_income: float
    total_expense: float
    net_savings: float
    savings_rate: float
    transaction_count: int
    income_count: int
    expense_count: int
    average_expense: float
    largest_expense: Optional[float] = None
    top_expense_category: Optional[str] = None


class DailySpendingItem(BaseModel):
    date: date
    day: int
    income: float
    expense: float
    net: float


class DailySpendingReportOut(BaseModel):
    month: str
    days_in_month: int
    total_income: float
    total_expense: float
    net_savings: float
    average_daily_expense: float
    peak_spending_day: Optional[date] = None
    peak_spending_amount: float = 0.0
    daily_records: list[DailySpendingItem]


class BudgetLimitCreate(BaseModel):
    category: Optional[str] = Field(default=None, max_length=100)
    monthly_limit: float = Field(gt=0)


class BudgetLimitUpdate(BaseModel):
    monthly_limit: float = Field(gt=0)


class BudgetLimitOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    category: Optional[str] = None
    monthly_limit: float
    created_at: datetime


class BudgetStatusOut(BudgetLimitOut):
    spent_this_month: float
    remaining: float
    is_over_limit: bool
    spent_percentage: float = 0.0
    is_near_limit: bool = False



class CreditCardCreate(BaseModel):
    bank_name: str = Field(min_length=1, max_length=200)
    card_name: Optional[str] = Field(default=None, max_length=200)
    limit_amount: float = Field(gt=0)
    current_debt: float = Field(default=0, ge=0)
    statement_day: int = Field(ge=1, le=31)
    due_day: int = Field(ge=1, le=31)
    note: Optional[str] = Field(default=None, max_length=1000)


class CreditCardUpdate(BaseModel):
    bank_name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    card_name: Optional[str] = Field(default=None, max_length=200)
    limit_amount: Optional[float] = Field(default=None, gt=0)
    current_debt: Optional[float] = Field(default=None, ge=0)
    statement_day: Optional[int] = Field(default=None, ge=1, le=31)
    due_day: Optional[int] = Field(default=None, ge=1, le=31)
    note: Optional[str] = Field(default=None, max_length=1000)


class CreditCardOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    bank_name: str
    card_name: Optional[str] = None
    limit_amount: float
    current_debt: float
    statement_day: int
    due_day: int
    note: Optional[str] = None
    created_at: datetime
    available_limit: float
    next_statement_date: date
    next_due_date: date
    total_installment_debt: float = 0.0
    active_installment_count: int = 0


class CreditCardUpcomingPayment(BaseModel):
    card_id: int
    bank_name: str
    card_name: Optional[str] = None
    current_debt: float
    due_date: date


class CreditCardUpcomingStatement(BaseModel):
    card_id: int
    bank_name: str
    card_name: Optional[str] = None
    statement_date: date


class CreditCardSummaryOut(BaseModel):
    total_cards: int
    total_limit: float
    total_debt: float
    total_available_limit: float
    total_installment_debt: float
    total_active_installments: int
    overall_utilization_rate: float
    next_payment_due: Optional[CreditCardUpcomingPayment] = None
    next_statement: Optional[CreditCardUpcomingStatement] = None


class CreditCardPayDebt(BaseModel):
    amount: float = Field(gt=0)
    occurred_on: Optional[date] = None
    note: Optional[str] = Field(default=None, max_length=1000)


class CreditCardPayDebtOut(BaseModel):
    card: CreditCardOut
    transaction: TransactionOut


class InstallmentPlanCreate(BaseModel):
    credit_card_id: int
    description: str = Field(min_length=1, max_length=200)
    category: Optional[str] = Field(default=None, max_length=100)
    total_amount: float = Field(gt=0)
    installment_count: int = Field(ge=1, le=60)
    first_due_date: Optional[date] = None
    first_payment_date: Optional[date] = None

    @model_validator(mode="before")
    @classmethod
    def resolve_dates(cls, data: Any) -> Any:
        if isinstance(data, dict):
            if not data.get("first_due_date") and data.get("first_payment_date"):
                data["first_due_date"] = data["first_payment_date"]
        return data


class InstallmentPlanUpdate(BaseModel):
    description: Optional[str] = Field(default=None, min_length=1, max_length=200)
    category: Optional[str] = Field(default=None, max_length=100)
    first_due_date: Optional[date] = None


class InstallmentPaymentUpdate(BaseModel):
    due_date: Optional[date] = None
    amount: Optional[float] = Field(default=None, gt=0)


class InstallmentPaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    installment_plan_id: int
    installment_number: int
    amount: float
    due_date: date
    paid_at: Optional[datetime] = None
    status: str
    transaction_id: Optional[int] = None


class InstallmentPlanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    credit_card_id: int
    description: str
    category: Optional[str] = None
    total_amount: float
    installment_count: int
    installment_amount: float
    first_due_date: date
    status: str
    created_at: datetime
    payments: list[InstallmentPaymentOut] = []
    paid_count: int = 0
    paid_amount: float = 0.0
    remaining_amount: float = 0.0
    card_name: Optional[str] = None
    bank_name: Optional[str] = None


class InstallmentPaymentPayOut(BaseModel):
    payment: InstallmentPaymentOut
    plan: InstallmentPlanOut
    transaction: TransactionOut


class AccountResetResponse(BaseModel):
    message: str
    detail: Optional[str] = None


class AccountBackupTransaction(BaseModel):
    source_id: Optional[int] = None
    amount: float = Field(gt=0)
    type: TransactionType
    category: Optional[str] = Field(default=None, max_length=100)
    note: Optional[str] = Field(default=None, max_length=1000)
    occurred_on: date
    credit_card_source_id: Optional[int] = None
    recurring_transaction_source_id: Optional[int] = None
    installment_plan_source_id: Optional[int] = None


class AccountBackupSubscription(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    amount: float = Field(gt=0)
    billing_cycle: BillingCycle = "monthly"
    next_due_date: date
    category: Optional[str] = Field(default=None, max_length=100)
    note: Optional[str] = Field(default=None, max_length=1000)
    is_active: bool = True
    last_paid_date: Optional[date] = None


class AccountBackupRecurringTransaction(BaseModel):
    source_id: Optional[int] = None
    name: str = Field(min_length=1, max_length=200)
    amount: float = Field(gt=0)
    type: TransactionType
    frequency: BillingCycle = "monthly"
    next_due_date: date
    category: Optional[str] = Field(default=None, max_length=100)
    note: Optional[str] = Field(default=None, max_length=1000)
    is_active: bool = True


class AccountBackupCreditCard(BaseModel):
    source_id: Optional[int] = None
    bank_name: str = Field(min_length=1, max_length=200)
    card_name: Optional[str] = Field(default=None, max_length=200)
    limit_amount: float = Field(gt=0)
    current_debt: float = Field(default=0, ge=0)
    statement_day: int = Field(ge=1, le=31)
    due_day: int = Field(ge=1, le=31)
    note: Optional[str] = Field(default=None, max_length=1000)


class AccountBackupCategory(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    type: CategoryType = "both"


class AccountBackupBudget(BaseModel):
    category: Optional[str] = Field(default=None, max_length=100)
    monthly_limit: float = Field(gt=0)


class AccountBackupInstallmentPayment(BaseModel):
    plan_source_id: Optional[int] = None
    installment_number: int
    amount: float = Field(gt=0)
    due_date: date
    paid_at: Optional[datetime] = None
    status: str = "pending"
    transaction_source_id: Optional[int] = None


class AccountBackupInstallmentPlan(BaseModel):
    source_id: Optional[int] = None
    credit_card_source_id: Optional[int] = None
    description: str = Field(min_length=1, max_length=200)
    category: Optional[str] = Field(default=None, max_length=100)
    total_amount: float = Field(gt=0)
    installment_count: int = Field(ge=1, le=60)
    installment_amount: float = Field(gt=0)
    first_due_date: date
    status: str = "active"
    created_at: Optional[datetime] = None


class AccountBackup(BaseModel):
    exported_at: Optional[datetime] = None
    transactions: list[AccountBackupTransaction] = []
    subscriptions: list[AccountBackupSubscription] = []
    recurring_transactions: list[AccountBackupRecurringTransaction] = []
    credit_cards: list[AccountBackupCreditCard] = []
    categories: list[AccountBackupCategory] = []
    budgets: list[AccountBackupBudget] = []
    installment_plans: list[AccountBackupInstallmentPlan] = []
    installment_payments: list[AccountBackupInstallmentPayment] = []


class AccountImportResult(BaseModel):
    transactions: int
    subscriptions: int
    recurring_transactions: int
    credit_cards: int
    categories: int
    budgets: int
    installment_plans: Optional[int] = None
    installment_payments: Optional[int] = None


StatementTransactionKind = Literal["expense", "refund", "credit_card_payment"]


class ParsedStatementTransaction(BaseModel):
    row_id: int = 0
    occurred_on: Optional[date] = None
    original_date: Optional[date] = None
    raw_date: str
    merchant: str = ""
    description: str
    original_description: str = ""
    amount: float = Field(gt=0)
    signed_amount: float = 0.0
    currency: str = "TRY"
    type: TransactionType
    transaction_kind: StatementTransactionKind = "expense"
    affects_expense_total: bool = True
    suggested_category: str
    confidence: float
    installment_info: Optional[str] = None
    needs_review: bool = False
    warnings: list[str] = []
    is_duplicate: bool = False
    duplicate_reason: Optional[str] = None
    selected_by_default: bool = True


class StatementParseResponse(BaseModel):
    bank_name: str
    card_last4: Optional[str] = None
    statement_date: Optional[date] = None
    currency: str = "TRY"
    statement_fingerprint: str = ""
    already_imported_statement: bool = False
    total_found: int
    selected_count: int = 0
    excluded_count: int = 0
    expense_count: int = 0
    refund_count: int = 0
    payment_count: int = 0
    review_count: int = 0
    duplicate_count: int = 0
    total_expenses: float = 0.0
    total_refunds: float = 0.0
    total_payments: float = 0.0
    signed_total_payments: float = 0.0
    net_movement: float = 0.0
    transactions: list[ParsedStatementTransaction]


class StatementConfirmItem(BaseModel):
    occurred_on: date
    description: str = Field(min_length=1, max_length=500)
    amount: float = Field(gt=0)
    currency: str = "TRY"
    type: TransactionType = "expense"
    transaction_kind: Optional[StatementTransactionKind] = None
    category: Optional[str] = None
    original_date: Optional[date] = None
    original_description: Optional[str] = None
    force_duplicate: bool = False


class StatementConfirmRequest(BaseModel):
    credit_card_id: Optional[int] = None
    statement_fingerprint: Optional[str] = None
    transactions: list[StatementConfirmItem]


class StatementConfirmResponse(BaseModel):
    imported_count: int
    skipped_duplicates: int = 0
    expense_count: int = 0
    refund_count: int = 0
    payment_count: int = 0
    total_expense: float
    total_refund: float = 0.0
    total_payment: float = 0.0
    total_income: float
    credit_card_id: Optional[int] = None

