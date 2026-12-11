from __future__ import annotations

from sqlalchemy import Boolean, Column, Float, Integer, String, Text

from backend.app.database.db import Base


class CustomerFeature(Base):
    __tablename__ = "customer_features"
    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(String, index=True)
    customer_id = Column(String, index=True)
    as_of_day = Column(Integer)
    recency_days = Column(Float)
    frequency_lifetime = Column(Float)
    monetary_lifetime = Column(Float)
    avg_basket_value = Column(Float)
    payload_json = Column(Text)


class CustomerSegment(Base):
    __tablename__ = "customer_segments"
    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(String, index=True)
    customer_id = Column(String, index=True)
    segment = Column(String)
    r_score = Column(Integer)
    f_score = Column(Integer)
    m_score = Column(Integer)
    kmeans_cluster = Column(Integer, nullable=True)


class CustomerPrediction(Base):
    __tablename__ = "customer_predictions"
    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(String, index=True)
    customer_id = Column(String, index=True)
    churn_proba = Column(Float)
    clv_revenue = Column(Float)
    clv_profit_assumed = Column(Float)
    clv_pred_future_revenue = Column(Float)


class ProductRecommendation(Base):
    __tablename__ = "product_recommendations"
    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(String, index=True)
    customer_id = Column(String, index=True)
    product_id = Column(String)
    score = Column(Float)
    type = Column(String)
    reason = Column(String)


class Campaign(Base):
    __tablename__ = "campaigns"
    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(String, index=True)
    name = Column(String)
    segment = Column(String)
    department = Column(String)
    reward_rate = Column(Float)
    budget = Column(Float)
    status = Column(String, default="draft")
    payload_json = Column(Text)


class RewardAllocation(Base):
    __tablename__ = "reward_allocations"
    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(String, index=True)
    customer_id = Column(String, index=True)
    reward_rate = Column(Float)
    reward_cost = Column(Float)
    net = Column(Float)
    status = Column(String)


class DecisionLog(Base):
    __tablename__ = "decisions"
    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(String, index=True)
    recommendation_id = Column(String)
    decision = Column(String)
    reason = Column(Text)
    payload_json = Column(Text)
