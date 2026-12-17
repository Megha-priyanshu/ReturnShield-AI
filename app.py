
import json
import streamlit as st
import pandas as pd
import plotly.express as px

from database import (
    initialize_database,
    get_table,
    get_order,
    get_dashboard_stats
)

from agent import (
    analyze_return,
    save_investigation
)

from feedback import (
    initialize_feedback,
    submit_feedback,
    get_feedback_records,
    VERIFIED_CAUSES
)

from screening import (
    initialize_screening,
    screen_shipment,
    save_screening,
    get_screening_history
)

from evaluation import (
    initialize_evaluation,
    compare_memory,
    save_evaluation,
    get_evaluation_history,
    get_evaluation_metrics
)

from benchmark import (
    run_benchmark,
    get_benchmark_results,
    calculate_benchmark_metrics,
    BENCHMARK_FILE
)


# ==========================================
# 1. APPLICATION CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="ReturnShield AI",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded"
)

initialize_database()
initialize_feedback()
initialize_screening()
initialize_evaluation()


# ==========================================
# 2. CUSTOM UI DESIGN
# ==========================================

st.markdown("""
<style>

.stApp {
    background-color: #0b1424;
    color: #e2e8f0;
}

[data-testid="stSidebar"] {
    background-color: #111c2e;
}

[data-testid="stMetric"] {
    background-color: #172538;
    padding: 18px;
    border: 1px solid #26384e;
    border-radius: 12px;
}

[data-testid="stMetricValue"] {
    color: #5eead4;
    font-size: 26px;
    white-space: normal;
    overflow-wrap: anywhere;
}

[data-testid="stMetricLabel"] {
    color: #cbd5e1;
}

.stButton > button,
.stDownloadButton > button,
.stFormSubmitButton > button {
    background-color: #0f766e;
    color: white;
    border: none;
    border-radius: 8px;
    padding: 10px 20px;
    font-weight: 600;
}

.stButton > button:hover,
.stDownloadButton > button:hover,
.stFormSubmitButton > button:hover {
    background-color: #115e59;
    color: white;
}

h1, h2, h3 {
    color: #f1f5f9;
}

[data-testid="stDataFrame"] {
    border-radius: 10px;
}

[data-testid="stExpander"] {
    background-color: #111c2e;
    border-radius: 8px;
}

[data-testid="stSidebar"] h1 {
    font-size: 26px;
}

</style>
""", unsafe_allow_html=True)


# ==========================================
# 3. HELPER FUNCTIONS
# ==========================================

def currency(value):
    return f"₹{float(value):,.0f}"


def format_accuracy(value):
    if value is None:
        return "—"

    return f"{value:.1f}%"


def style_chart(fig):

    fig.update_layout(
        paper_bgcolor="#172538",
        plot_bgcolor="#172538",
        font_color="#e2e8f0",
        margin=dict(
            l=20,
            r=20,
            t=30,
            b=20
        )
    )

    return fig


def display_metrics(items):

    columns = st.columns(len(items))

    for column, item in zip(columns, items):

        column.metric(
            item[0],
            item[1]
        )


def display_table(df, columns=None):

    if columns is not None:

        available = [
            col for col in columns
            if col in df.columns
        ]

        df = df[available]

    st.dataframe(
        df,
        width="stretch",
        hide_index=True
    )


def display_memories(memories):

    if not memories:

        st.caption("No memories retrieved.")

        return

    for i, memory in enumerate(
        memories,
        start=1
    ):

        st.markdown(f"**Memory M{i}**")

        st.write(memory)

        st.divider()


def display_evidence(evidence):

    if not evidence:

        st.caption("No historical evidence.")

        return

    if isinstance(evidence, list):

        for item in evidence:

            st.write("•", item)

    else:

        st.write(evidence)


def download_csv(df, label, filename):

    st.download_button(
        label=label,
        data=df.to_csv(
            index=False
        ).encode("utf-8"),
        file_name=filename,
        mime="text/csv",
        key=f"download_{filename}"
    )


def download_json(data, label, filename):

    st.download_button(
        label=label,
        data=json.dumps(
            data,
            indent=2,
            default=str
        ),
        file_name=filename,
        mime="application/json",
        key=f"download_{filename}"
    )


def show_error(message, error):

    st.error(
        f"{message}: {type(error).__name__}"
    )


def agent_comparison_chart(
    baseline,
    memory,
    metric_name,
    percentage=False
):

    chart_data = pd.DataFrame({
        "Agent": [
            "Memory OFF",
            "Memory ON"
        ],
        metric_name: [
            baseline,
            memory
        ]
    })

    fig = px.bar(
        chart_data,
        x="Agent",
        y=metric_name,
        color="Agent",
        color_discrete_map={
            "Memory OFF": "#64748b",
            "Memory ON": "#14b8a6"
        },
        template="plotly_dark",
        text_auto=True
    )

    fig.update_layout(
        showlegend=False,
        xaxis_title=""
    )

    if percentage:

        fig.update_yaxes(
            range=[0, 105],
            title="Accuracy (%)"
        )

    st.plotly_chart(
        style_chart(fig),
        width="stretch"
    )


def get_available_orders(
    exclude_investigated=False
):

    orders = get_table("orders")

    returns = get_table("returns")

    excluded = set(
        returns["order_id"].astype(str)
    )

    if exclude_investigated:

        investigations = get_table(
            "investigations"
        )

        excluded.update(
            investigations[
                "order_id"
            ].astype(str)
        )

    return orders[
        ~orders["order_id"].astype(str).isin(
            excluded
        )
    ].copy()


def select_order(orders, label, key):

    if orders.empty:

        st.caption("No eligible orders.")

        return None

    labels = {}

    for _, row in orders.iterrows():

        labels[row["order_id"]] = (
            f"{row['order_id']} | "
            f"{row['product_name']} | "
            f"Batch {row['batch_id']}"
        )

    order_id = st.selectbox(
        label,
        orders["order_id"].tolist(),
        format_func=lambda value: labels[value],
        key=key
    )

    return get_order(order_id)


def display_order_details(order):

    display_metrics([
        (
            "Product",
            order["product_name"]
        ),
        (
            "Batch",
            order["batch_id"]
        ),
        (
            "Unit Price",
            currency(order["unit_price"])
        )
    ])

    left, right = st.columns(2)

    with left:

        st.write(
            "**Supplier:**",
            order["supplier_id"]
        )

        st.write(
            "**Warehouse:**",
            order["warehouse_id"]
        )

    with right:

        st.write(
            "**Delivery Partner:**",
            order["delivery_partner"]
        )

        st.write(
            "**Order Date:**",
            order["order_date"]
        )


def get_flagged_shipments():

    history = get_screening_history()

    latest = history.drop_duplicates(
        subset="shipment_id",
        keep="first"
    )

    flagged = latest[
        latest["risk_level"].isin(
            ["High", "Medium"]
        )
    ]

    return latest, flagged


# ==========================================
# 4. SIDEBAR NAVIGATION
# ==========================================

st.sidebar.title("🛡️ ReturnShield AI")

st.sidebar.caption(
    "Return Intelligence & Loss Prevention"
)

st.sidebar.divider()

page = st.sidebar.radio(
    "Navigation",
    [
        "Dashboard",
        "Return Investigation",
        "Feedback & Learning",
        "Shipment Screening",
        "Memory Lab",
        "Benchmark Analytics"
    ]
)

st.sidebar.divider()

st.sidebar.markdown(
    "### Intelligence Engine"
)

st.sidebar.write("AI Engine: Groq")

st.sidebar.write("Agent Memory: Hindsight")

st.sidebar.write("Database: SQLite")

st.sidebar.divider()

st.sidebar.caption(
    "Investigate. Remember. Correct. Prevent."
)


# ==========================================
# 5. APPLICATION HEADER
# ==========================================

st.title("🛡️ ReturnShield AI")

st.caption(
    "Self-Learning Return Intelligence "
    "& Preventive Risk Management"
)


# ==========================================
# PAGE 1: DASHBOARD
# ==========================================

if page == "Dashboard":

    st.header("Return Intelligence Dashboard")

    stats = get_dashboard_stats()

    returns = get_table("returns")

    investigations = get_table(
        "investigations"
    )

    feedback = get_feedback_records()

    evaluation_metrics = (
        get_evaluation_metrics()
    )

    benchmark_results = (
        get_benchmark_results()
    )

    benchmark_metrics = (
        calculate_benchmark_metrics(
            benchmark_results
        )
    )

    stored_feedback = feedback[
        feedback["memory_status"] == "Stored"
    ]

    new_corrections = stored_feedback[
        stored_feedback[
            "prediction_correct"
        ] == 0
    ]

    latest_screenings, flagged = (
        get_flagged_shipments()
    )

    # ======================================
    # BUSINESS OVERVIEW
    # ======================================

    display_metrics([
        (
            "Total Orders",
            stats["total_orders"]
        ),
        (
            "Historical Returns",
            stats["historical_returns"]
        ),
        (
            "AI Investigations",
            len(investigations)
        ),
        (
            "Pending Shipments",
            stats["pending_shipments"]
        )
    ])

    display_metrics([
        (
            "Manufacturing Defects",
            stats["manufacturing_defects"]
        ),
        (
            "Historical Return Value",
            currency(
                stats["total_return_value"]
            )
        ),
        (
            "Verified Experiences",
            len(stored_feedback)
        ),
        (
            "Shipments Flagged",
            len(flagged)
        )
    ])

    st.divider()

    st.subheader("Learning & Prevention")

    display_metrics([
        (
            "Historical Corrections",
            stats["historical_corrections"]
        ),
        (
            "New AI Corrections",
            len(new_corrections)
        ),
        (
            "Flagged Shipment Value",
            currency(
                flagged["risk_exposure"].sum()
            )
        ),
        (
            "Units Requiring Review",
            int(flagged["quantity"].sum())
        )
    ])

    st.caption(
        "Flagged shipment value represents "
        "potential exposure, not realized savings."
    )

    # ======================================
    # ROOT CAUSE ANALYTICS
    # ======================================

    st.divider()

    left, right = st.columns(2)

    with left:

        st.subheader("Verified Root Causes")

        cause_counts = (
            returns["verified_cause"]
            .value_counts()
            .reset_index()
        )

        cause_counts.columns = [
            "Root Cause",
            "Count"
        ]

        fig = px.bar(
            cause_counts,
            x="Count",
            y="Root Cause",
            orientation="h",
            color="Count",
            color_continuous_scale="Teal",
            template="plotly_dark",
            text_auto=True
        )

        fig.update_layout(
            showlegend=False,
            coloraxis_showscale=False,
            yaxis={
                "categoryorder":
                    "total ascending"
            }
        )

        st.plotly_chart(
            style_chart(fig),
            width="stretch"
        )

    with right:

        st.subheader("Return Distribution")

        fig = px.pie(
            returns,
            names="verified_cause",
            hole=0.55,
            template="plotly_dark"
        )

        st.plotly_chart(
            style_chart(fig),
            width="stretch"
        )

    # ======================================
    # BATCH ANALYTICS
    # ======================================

    st.subheader(
        "Returns by Manufacturing Batch"
    )

    batch_counts = (
        returns.groupby("batch_id")
        .size()
        .reset_index(name="Return Count")
        .sort_values(
            "Return Count",
            ascending=False
        )
    )

    fig = px.bar(
        batch_counts,
        x="batch_id",
        y="Return Count",
        color="Return Count",
        color_continuous_scale="Teal",
        template="plotly_dark",
        text_auto=True
    )

    fig.update_layout(
        coloraxis_showscale=False,
        xaxis_title="Manufacturing Batch",
        yaxis_title="Number of Returns"
    )

    st.plotly_chart(
        style_chart(fig),
        width="stretch"
    )

    st.caption(
        "Return counts by batch, not defect rates."
    )

    # ======================================
    # SHIPMENT RISK ANALYTICS
    # ======================================

    if not latest_screenings.empty:

        st.subheader(
            "Shipment Risk Distribution"
        )

        risk_counts = (
            latest_screenings["risk_level"]
            .value_counts()
            .reset_index()
        )

        risk_counts.columns = [
            "Risk Level",
            "Shipments"
        ]

        fig = px.bar(
            risk_counts,
            x="Risk Level",
            y="Shipments",
            color="Risk Level",
            color_discrete_map={
                "High": "#ef4444",
                "Medium": "#f59e0b",
                "Low": "#14b8a6",
                "Unknown": "#94a3b8"
            },
            template="plotly_dark",
            text_auto=True
        )

        fig.update_layout(
            showlegend=False
        )

        st.plotly_chart(
            style_chart(fig),
            width="stretch"
        )

    # ======================================
    # BENCHMARK PERFORMANCE
    # ======================================

    if benchmark_metrics:

        st.divider()

        st.subheader(
            "Automated Benchmark Performance"
        )

        display_metrics([
            (
                "Completed Cases",
                benchmark_metrics["total_cases"]
            ),
            (
                "Memory OFF Accuracy",
                format_accuracy(
                    benchmark_metrics[
                        "baseline_accuracy"
                    ]
                )
            ),
            (
                "Memory ON Accuracy",
                format_accuracy(
                    benchmark_metrics[
                        "memory_accuracy"
                    ]
                )
            ),
            (
                "Accuracy Difference",
                f"{benchmark_metrics['accuracy_improvement_pp']:+.1f} pp"
            )
        ])

        agent_comparison_chart(
            benchmark_metrics[
                "baseline_accuracy"
            ],
            benchmark_metrics[
                "memory_accuracy"
            ],
            "Benchmark Accuracy",
            percentage=True
        )

        st.caption(
            "Measured against synthetic "
            "benchmark labels."
        )

    elif evaluation_metrics["labeled_cases"] > 0:

        st.subheader(
            "Memory Intelligence Performance"
        )

        agent_comparison_chart(
            evaluation_metrics[
                "baseline_accuracy"
            ],
            evaluation_metrics[
                "memory_accuracy"
            ],
            "Live Test Accuracy",
            percentage=True
        )

        st.caption(
            f"Based on "
            f"{evaluation_metrics['labeled_cases']} "
            "unique labeled live test cases."
        )

    # ======================================
    # HISTORICAL RETURN RECORDS
    # ======================================

    st.divider()

    st.subheader(
        "Historical Return Records"
    )

    selected_cause = st.selectbox(
        "Filter by root cause",
        ["All"] + sorted(
            returns["verified_cause"]
            .dropna()
            .unique()
            .tolist()
        ),
        key="dashboard_cause"
    )

    filtered = returns.copy()

    if selected_cause != "All":

        filtered = filtered[
            filtered["verified_cause"]
            == selected_cause
        ]

    display_table(
        filtered,
        [
            "return_id",
            "order_id",
            "product_name",
            "batch_id",
            "complaint",
            "initial_cause",
            "verified_cause",
            "return_value"
        ]
    )

    download_csv(
        filtered,
        "Download Return Records",
        "historical_returns.csv"
    )

    # ======================================
    # RECENT INVESTIGATIONS
    # ======================================

    st.divider()

    st.subheader(
        "Recent AI Investigations"
    )

    if investigations.empty:

        st.caption(
            "No investigation records."
        )

    else:

        recent = investigations.sort_values(
            "investigation_id",
            ascending=False
        ).head(10)

        display_table(
            recent,
            [
                "investigation_id",
                "order_id",
                "product_name",
                "batch_id",
                "predicted_cause",
                "status",
                "created_at"
            ]
        )

    st.caption(
        "Data source: Synthetic e-commerce "
        "demonstration dataset."
    )


# ==========================================
# PAGE 2: RETURN INVESTIGATION
# ==========================================

elif page == "Return Investigation":

    st.header("AI Return Investigation")

    available_orders = get_available_orders()

    order = select_order(
        available_orders,
        "Select Order",
        "investigation_order"
    )

    if order:

        order_id = order["order_id"]

        st.subheader("Order Information")

        display_order_details(order)

        st.divider()

        complaint = st.text_area(
            "Customer Complaint",
            placeholder=(
                "Describe the customer complaint..."
            ),
            height=130,
            key=f"complaint_{order_id}"
        )

        use_memory = st.toggle(
            "Enable Hindsight Memory",
            value=True,
            key="return_memory"
        )

        # ==================================
        # RUN INVESTIGATION
        # ==================================

        if st.button(
            "Analyze Return",
            type="primary"
        ):

            if not complaint.strip():

                st.error(
                    "Enter a customer complaint."
                )

            else:

                st.session_state.pop(
                    "latest_investigation",
                    None
                )

                try:

                    with st.spinner(
                        "Analyzing return..."
                    ):

                        result = analyze_return(
                            order,
                            complaint.strip(),
                            use_memory
                        )

                        investigation_id = (
                            save_investigation(
                                order,
                                complaint.strip(),
                                result
                            )
                        )

                    st.session_state[
                        "latest_investigation"
                    ] = {
                        "id": investigation_id,
                        "order_id": order_id,
                        "complaint":
                            complaint.strip(),
                        "result": result
                    }

                except Exception as e:

                    show_error(
                        "Investigation failed",
                        e
                    )

        # ==================================
        # INVESTIGATION RESULTS
        # ==================================

        saved = st.session_state.get(
            "latest_investigation"
        )

        if (
            saved
            and saved["order_id"] == order_id
            and saved["complaint"]
            == complaint.strip()
            and saved["result"].get(
                "memory_enabled"
            ) == use_memory
        ):

            result = saved["result"]

            st.divider()

            st.subheader(
                "AI Investigation Result"
            )

            st.caption(
                f"Investigation #{saved['id']} | "
                + (
                    "Memory ON"
                    if use_memory
                    else "Memory OFF"
                )
            )

            display_metrics([
                (
                    "Predicted Root Cause",
                    result.get(
                        "predicted_cause",
                        "Insufficient Evidence"
                    )
                ),
                (
                    "Risk Level",
                    result.get(
                        "risk_level",
                        "Unknown"
                    )
                ),
                (
                    "Memories Supplied",
                    result.get(
                        "memory_count",
                        0
                    )
                )
            ])

            st.subheader("AI Reasoning")

            st.write(
                result.get("reasoning", "")
            )

            st.subheader("Recommended Action")

            st.write(
                result.get(
                    "recommendation",
                    ""
                )
            )

            st.subheader("Preventive Action")

            st.write(
                result.get(
                    "preventive_action",
                    ""
                )
            )

            st.subheader(
                "Hindsight Memory Impact"
            )

            st.write(
                result.get(
                    "memory_impact",
                    ""
                )
            )

            with st.expander(
                "AI-selected Historical Evidence"
            ):

                display_evidence(
                    result.get(
                        "historical_evidence",
                        []
                    )
                )

            with st.expander(
                "Retrieved Hindsight Memories"
            ):

                display_memories(
                    result.get(
                        "retrieved_memories",
                        []
                    )
                )

            investigations = get_table(
                "investigations"
            )

            selected = investigations[
                investigations["investigation_id"]
                == saved["id"]
            ]

            status = (
                selected.iloc[0]["status"]
                if not selected.empty
                else "Pending"
            )

            st.caption(
                f"Investigation status: {status}"
            )

            download_json(
                saved,
                "Download Investigation Report",
                f"investigation_{saved['id']}.json"
            )

    # ======================================
    # INVESTIGATION HISTORY
    # ======================================

    st.divider()

    with st.expander(
        "Investigation History"
    ):

        investigations = get_table(
            "investigations"
        )

        display_table(
            investigations.sort_values(
                "investigation_id",
                ascending=False
            )
        )


# ==========================================
# PAGE 3: FEEDBACK & LEARNING
# ==========================================

elif page == "Feedback & Learning":

    st.header(
        "Investigation Feedback & Learning"
    )

    returns = get_table("returns")

    investigations = get_table(
        "investigations"
    )

    feedback = get_feedback_records()

    stored_feedback = feedback[
        feedback["memory_status"] == "Stored"
    ]

    historical_corrections = returns[
        returns["initial_cause"]
        != returns["verified_cause"]
    ]

    pending = investigations[
        investigations["status"] == "Pending"
    ]

    new_corrections = stored_feedback[
        stored_feedback[
            "prediction_correct"
        ] == 0
    ]

    # ======================================
    # LEARNING METRICS
    # ======================================

    display_metrics([
        (
            "Pending Verification",
            len(pending)
        ),
        (
            "Verified Experiences",
            len(stored_feedback)
        ),
        (
            "New Learning Corrections",
            len(new_corrections)
        ),
        (
            "Historical Corrections",
            len(historical_corrections)
        )
    ])

    st.divider()

    st.subheader(
        "Verification Workspace"
    )

    if pending.empty:

        st.caption(
            "No pending investigations."
        )

    else:

        labels = {}

        for _, row in pending.iterrows():

            labels[row["investigation_id"]] = (
                f"Investigation "
                f"#{row['investigation_id']} | "
                f"{row['product_name']} | "
                f"{row['batch_id']}"
            )

        investigation_id = st.selectbox(
            "Select Investigation",
            pending[
                "investigation_id"
            ].tolist(),
            format_func=lambda value:
                labels[value]
        )

        selected = pending[
            pending["investigation_id"]
            == investigation_id
        ].iloc[0]

        display_metrics([
            (
                "Product",
                selected["product_name"]
            ),
            (
                "Batch",
                selected["batch_id"]
            ),
            (
                "Initial AI Prediction",
                selected["predicted_cause"]
            )
        ])

        st.markdown(
            "**Customer Complaint**"
        )

        st.write(selected["complaint"])

        st.markdown(
            "**Initial Recommendation**"
        )

        st.write(
            selected["recommendation"]
        )

        st.divider()

        st.subheader(
            "Quality Inspection Findings"
        )

        # ==================================
        # HUMAN FEEDBACK FORM
        # ==================================

        with st.form(
            f"feedback_form_{investigation_id}"
        ):

            verified_cause = st.selectbox(
                "Verified Root Cause",
                VERIFIED_CAUSES,
                index=None,
                placeholder=(
                    "Select verified cause"
                )
            )

            evidence = st.text_area(
                "Inspection Evidence",
                placeholder=(
                    "Enter verified "
                    "inspection findings..."
                ),
                height=130
            )

            corrective_action = st.text_area(
                "Corrective Action",
                placeholder=(
                    "Enter the corrective action..."
                ),
                height=100
            )

            submitted = st.form_submit_button(
                "Verify & Learn",
                type="primary"
            )

        if submitted:

            if (
                verified_cause is None
                or not evidence.strip()
                or not corrective_action.strip()
            ):

                st.error(
                    "Complete all inspection fields."
                )

            else:

                try:

                    with st.spinner(
                        "Saving verified experience..."
                    ):

                        learning_result = (
                            submit_feedback(
                                int(investigation_id),
                                verified_cause,
                                evidence.strip(),
                                corrective_action.strip()
                            )
                        )

                    st.session_state[
                        "latest_learning_result"
                    ] = learning_result

                    st.rerun()

                except Exception as e:

                    show_error(
                        "Verification failed",
                        e
                    )

    # ======================================
    # LEARNING OUTCOME
    # ======================================

    latest = st.session_state.get(
        "latest_learning_result"
    )

    if latest:

        st.divider()

        st.subheader(
            "Latest Learning Outcome"
        )

        display_metrics([
            (
                "Initial Prediction",
                latest["predicted_cause"]
            ),
            (
                "Verified Outcome",
                latest["verified_cause"]
            ),
            (
                "Memory Status",
                latest["memory_status"]
            )
        ])

        if latest["prediction_correct"]:

            st.success(
                "Prediction reinforced through "
                "verified feedback."
            )

        else:

            st.success(
                "Previous assumption corrected "
                "and retained in Hindsight."
            )

        st.write(latest["lesson"])

    # ======================================
    # LEARNING HISTORY
    # ======================================

    st.divider()

    st.subheader(
        "Verified Learning History"
    )

    if feedback.empty:

        st.caption(
            "No feedback records."
        )

    else:

        display_table(
            feedback,
            [
                "investigation_id",
                "product_name",
                "batch_id",
                "predicted_cause",
                "verified_cause",
                "evidence",
                "corrective_action",
                "memory_status",
                "created_at"
            ]
        )

        download_csv(
            feedback,
            "Download Learning History",
            "verified_feedback.csv"
        )

    with st.expander(
        "Historical Learning Records"
    ):

        display_table(
            historical_corrections,
            [
                "return_id",
                "product_name",
                "batch_id",
                "initial_cause",
                "verified_cause",
                "investigation_evidence"
            ]
        )


# ==========================================
# PAGE 4: SHIPMENT SCREENING
# ==========================================

elif page == "Shipment Screening":

    st.header(
        "Preventive Shipment Screening"
    )

    shipments = get_table("shipments")

    pending_shipments = shipments[
        shipments["status"] == "Pending"
    ]

    history = get_screening_history()

    latest_assessments, flagged = (
        get_flagged_shipments()
    )

    # ======================================
    # SCREENING METRICS
    # ======================================

    display_metrics([
        (
            "Upcoming Shipments",
            len(pending_shipments)
        ),
        (
            "Shipments Screened",
            len(latest_assessments)
        ),
        (
            "Shipments Flagged",
            len(flagged)
        ),
        (
            "Flagged Shipment Value",
            currency(
                flagged["risk_exposure"].sum()
            )
        )
    ])

    st.divider()

    st.subheader(
        "Shipment Workspace"
    )

    if pending_shipments.empty:

        st.caption(
            "No pending shipments."
        )

    else:

        labels = {}

        for _, row in pending_shipments.iterrows():

            labels[row["shipment_id"]] = (
                f"{row['shipment_id']} | "
                f"{row['product_name']} | "
                f"Batch {row['batch_id']}"
            )

        shipment_id = st.selectbox(
            "Select Shipment",
            pending_shipments[
                "shipment_id"
            ].tolist(),
            format_func=lambda value:
                labels[value]
        )

        shipment = pending_shipments[
            pending_shipments["shipment_id"]
            == shipment_id
        ].iloc[0].to_dict()

        display_metrics([
            (
                "Product",
                shipment["product_name"]
            ),
            (
                "Batch",
                shipment["batch_id"]
            ),
            (
                "Quantity",
                int(shipment["quantity"])
            ),
            (
                "Shipment Value",
                currency(
                    shipment["shipment_value"]
                )
            )
        ])

        left, right = st.columns(2)

        with left:

            st.write(
                "**Supplier:**",
                shipment["supplier_id"]
            )

        with right:

            st.write(
                "**Warehouse:**",
                shipment["warehouse_id"]
            )

        use_memory = st.toggle(
            "Enable Hindsight Memory",
            value=True,
            key="shipment_memory"
        )

        # ==================================
        # RUN SCREENING
        # ==================================

        if st.button(
            "Screen Shipment",
            type="primary"
        ):

            st.session_state.pop(
                "latest_screening",
                None
            )

            try:

                with st.spinner(
                    "Assessing shipment risk..."
                ):

                    result = screen_shipment(
                        shipment,
                        use_memory
                    )

                    assessment_id = save_screening(
                        shipment,
                        result
                    )

                st.session_state[
                    "latest_screening"
                ] = {
                    "id": assessment_id,
                    "shipment_id": shipment_id,
                    "result": result
                }

                st.rerun()

            except Exception as e:

                show_error(
                    "Screening failed",
                    e
                )

        # ==================================
        # SCREENING RESULTS
        # ==================================

        saved = st.session_state.get(
            "latest_screening"
        )

        if (
            saved
            and saved["shipment_id"]
            == shipment_id
            and saved["result"].get(
                "memory_enabled"
            ) == use_memory
        ):

            result = saved["result"]

            st.divider()

            st.subheader(
                "Shipment Risk Assessment"
            )

            st.caption(
                f"Assessment #{saved['id']} | "
                + (
                    "Memory ON"
                    if use_memory
                    else "Memory OFF"
                )
            )

            display_metrics([
                (
                    "Risk Level",
                    result["risk_level"]
                ),
                (
                    "Memories Supplied",
                    result["memory_count"]
                ),
                (
                    "Flagged Shipment Value",
                    currency(
                        result["risk_exposure"]
                    )
                )
            ])

            risk_colors = {
                "High": "#ef4444",
                "Medium": "#f59e0b",
                "Low": "#14b8a6",
                "Unknown": "#94a3b8"
            }

            risk_level = result["risk_level"]

            if risk_level not in risk_colors:

                risk_level = "Unknown"

            risk_color = risk_colors[
                risk_level
            ]

            st.markdown(
                f"""
                <div style="
                    background-color:#172538;
                    border-left:5px solid {risk_color};
                    padding:18px;
                    border-radius:10px;
                    margin-bottom:15px;
                ">
                    <h3 style="color:{risk_color};">
                        {risk_level} Risk
                    </h3>
                    <p>Shipment assessment completed</p>
                </div>
                """,
                unsafe_allow_html=True
            )

            st.subheader("Primary Risk")

            st.write(
                result.get(
                    "primary_risk",
                    ""
                )
            )

            st.subheader("Risk Analysis")

            st.write(
                result.get(
                    "reasoning",
                    ""
                )
            )

            st.subheader(
                "Recommended Action"
            )

            st.write(
                result.get(
                    "recommended_action",
                    ""
                )
            )

            # ==============================
            # INSPECTION CHECKLIST
            # ==============================

            st.subheader(
                "Quality Inspection Checklist"
            )

            checklist = result.get(
                "inspection_checklist",
                []
            )

            if isinstance(checklist, list):

                completed = 0

                for i, item in enumerate(
                    checklist
                ):

                    checked = st.checkbox(
                        str(item),
                        key=(
                            f"inspection_"
                            f"{saved['id']}_{i}"
                        )
                    )

                    if checked:

                        completed += 1

                if checklist:

                    st.progress(
                        completed / len(checklist)
                    )

                    st.caption(
                        f"{completed}/{len(checklist)} "
                        "inspection tasks checked"
                    )

            st.subheader(
                "Hindsight Memory Impact"
            )

            st.write(
                result.get(
                    "memory_impact",
                    ""
                )
            )

            with st.expander(
                "AI-selected Historical Evidence"
            ):

                memories = result.get(
                    "retrieved_memories",
                    []
                )

                cited_ids = result.get(
                    "historical_evidence",
                    []
                )

                if not cited_ids:

                    st.caption(
                        "No cited historical evidence."
                    )

                for memory_id in cited_ids:

                    if (
                        isinstance(memory_id, str)
                        and memory_id.startswith("M")
                        and memory_id[1:].isdigit()
                    ):

                        index = int(
                            memory_id[1:]
                        ) - 1

                        if 0 <= index < len(memories):

                            st.markdown(
                                f"**{memory_id}**"
                            )

                            st.write(
                                memories[index]
                            )

            with st.expander(
                "Hindsight Reflection"
            ):

                st.write(
                    result.get("reflection")
                    or "No reflection available."
                )

            with st.expander(
                "All Retrieved Memories"
            ):

                display_memories(
                    result.get(
                        "retrieved_memories",
                        []
                    )
                )

            st.caption(
                "Assessment status: "
                "Awaiting warehouse review"
            )

            download_json(
                saved,
                "Download Assessment",
                f"shipment_assessment_{saved['id']}.json"
            )

    # ======================================
    # SHIPMENT HISTORY
    # ======================================

    st.divider()

    with st.expander(
        "Upcoming Shipments"
    ):

        display_table(
            pending_shipments
        )

    st.subheader(
        "Screening History"
    )

    if history.empty:

        st.caption(
            "No shipment assessments."
        )

    else:

        report_columns = [
            "assessment_id",
            "shipment_id",
            "product_name",
            "batch_id",
            "quantity",
            "risk_level",
            "shipment_value",
            "risk_exposure",
            "recommended_action",
            "created_at"
        ]

        display_history = history[
            report_columns
        ]

        display_table(
            display_history
        )

        download_csv(
            display_history,
            "Download Screening Report",
            "shipment_screening.csv"
        )


# ==========================================
# PAGE 5: MEMORY INTELLIGENCE LAB
# ==========================================

elif page == "Memory Lab":

    st.header(
        "Memory Intelligence Lab"
    )

    metrics = get_evaluation_metrics()

    improvement = metrics[
        "improvement"
    ]

    display_metrics([
        (
            "Experiments",
            metrics["total_experiments"]
        ),
        (
            "Baseline Accuracy",
            format_accuracy(
                metrics["baseline_accuracy"]
            )
        ),
        (
            "Memory Accuracy",
            format_accuracy(
                metrics["memory_accuracy"]
            )
        ),
        (
            "Accuracy Difference",
            (
                f"{improvement:+.1f} pp"
                if improvement is not None
                else "—"
            )
        )
    ])

    st.caption(
        f"Unique labeled live test cases: "
        f"{metrics['labeled_cases']}"
    )

    st.divider()

    comparison_tab, analytics_tab, logs_tab = (
        st.tabs([
            "Live Comparison",
            "Performance Analytics",
            "Hindsight Activity"
        ])
    )

    # ======================================
    # TAB 1: LIVE COMPARISON
    # ======================================

    with comparison_tab:

        st.subheader(
            "Experiment Workspace"
        )

        available_orders = (
            get_available_orders()
        )

        order = select_order(
            available_orders,
            "Select Test Order",
            "evaluation_order"
        )

        if order:

            order_id = order["order_id"]

            display_order_details(order)

            complaint = st.text_area(
                "Customer Complaint",
                placeholder=(
                    "Enter a complaint "
                    "for comparison..."
                ),
                height=120,
                key=f"evaluation_{order_id}"
            )

            expected_cause = st.selectbox(
                "Known Synthetic Test Outcome",
                ["Not specified"]
                + list(VERIFIED_CAUSES)
                + ["Insufficient Evidence"],
                key=f"expected_{order_id}"
            )

            if expected_cause == "Not specified":

                expected_cause = None

            # ==============================
            # RUN MEMORY COMPARISON
            # ==============================

            if st.button(
                "Run Memory Comparison",
                type="primary"
            ):

                if not complaint.strip():

                    st.error(
                        "Enter a customer complaint."
                    )

                else:

                    st.session_state.pop(
                        "latest_comparison",
                        None
                    )

                    try:

                        with st.spinner(
                            "Running both AI agents..."
                        ):

                            comparison = compare_memory(
                                order,
                                complaint.strip(),
                                expected_cause
                            )

                            evaluation_id = (
                                save_evaluation(
                                    comparison
                                )
                            )

                        st.session_state[
                            "latest_comparison"
                        ] = {
                            "id": evaluation_id,
                            "comparison": comparison
                        }

                        st.rerun()

                    except Exception as e:

                        show_error(
                            "Comparison failed",
                            e
                        )

            # ==============================
            # COMPARISON RESULTS
            # ==============================

            saved = st.session_state.get(
                "latest_comparison"
            )

            if (
                saved
                and saved["comparison"]["order_id"]
                == order_id
                and saved["comparison"]["complaint"]
                == complaint.strip()
                and saved["comparison"]["expected_cause"]
                == expected_cause
            ):

                comparison = saved["comparison"]

                st.divider()

                st.subheader(
                    "Investigation Comparison"
                )

                st.caption(
                    f"Experiment #{saved['id']}"
                )

                st.write(
                    "**Analyzed Complaint:**",
                    comparison["complaint"]
                )

                left, right = st.columns(2)

                for column, mode, title in [
                    (
                        left,
                        "baseline",
                        "Memory OFF"
                    ),
                    (
                        right,
                        "memory",
                        "Memory ON"
                    )
                ]:

                    with column:

                        st.markdown(
                            f"### {title}"
                        )

                        experiment = comparison[
                            mode
                        ]

                        result = experiment[
                            "result"
                        ]

                        st.metric(
                            "Predicted Root Cause",
                            experiment[
                                "predicted_cause"
                            ]
                        )

                        display_metrics([
                            (
                                "Risk Level",
                                result.get(
                                    "risk_level",
                                    "Unknown"
                                )
                            ),
                            (
                                "Memories",
                                experiment[
                                    "memory_count"
                                ]
                            )
                        ])

                        st.metric(
                            "Response Time",
                            f"{experiment['response_time']}s"
                        )

                        st.markdown(
                            "**AI Reasoning**"
                        )

                        st.write(
                            result.get(
                                "reasoning",
                                ""
                            )
                        )

                        st.markdown(
                            "**Recommended Action**"
                        )

                        st.write(
                            result.get(
                                "recommendation",
                                ""
                            )
                        )

                        st.markdown(
                            "**Preventive Action**"
                        )

                        st.write(
                            result.get(
                                "preventive_action",
                                ""
                            )
                        )

                        correct = comparison.get(
                            f"{mode}_correct"
                        )

                        if correct is not None:

                            st.write(
                                "**Test Outcome:**",
                                (
                                    "Correct"
                                    if correct
                                    else "Incorrect"
                                )
                            )

                # ==========================
                # MEMORY IMPACT
                # ==========================

                st.divider()

                st.subheader("Memory Impact")

                baseline = comparison[
                    "baseline"
                ]

                memory = comparison[
                    "memory"
                ]

                latency = (
                    memory["response_time"]
                    - baseline["response_time"]
                )

                display_metrics([
                    (
                        "Prediction Changed",
                        (
                            "Yes"
                            if comparison[
                                "prediction_changed"
                            ]
                            else "No"
                        )
                    ),
                    (
                        "Historical Memories",
                        memory["memory_count"]
                    ),
                    (
                        "Response Time Difference",
                        f"{latency:+.2f}s"
                    )
                ])

                st.write(
                    memory["result"].get(
                        "memory_impact",
                        ""
                    )
                )

                if comparison["expected_cause"]:

                    st.write(
                        "**Known Test Outcome:**",
                        comparison[
                            "expected_cause"
                        ]
                    )

                agent_comparison_chart(
                    baseline["response_time"],
                    memory["response_time"],
                    "Response Time (seconds)"
                )

                with st.expander(
                    "AI-selected Historical Evidence"
                ):

                    display_evidence(
                        memory["result"].get(
                            "historical_evidence",
                            []
                        )
                    )

                with st.expander(
                    "Actual Hindsight Memories"
                ):

                    display_memories(
                        memory["result"].get(
                            "retrieved_memories",
                            []
                        )
                    )

                download_json(
                    comparison,
                    "Download Comparison Report",
                    f"memory_comparison_{saved['id']}.json"
                )

    # ======================================
    # TAB 2: PERFORMANCE ANALYTICS
    # ======================================

    with analytics_tab:

        st.subheader(
            "Evaluation Performance"
        )

        history = get_evaluation_history()

        if history.empty:

            st.caption(
                "No evaluation records."
            )

        else:

            display_metrics([
                (
                    "Average Baseline Time",
                    f"{metrics['average_baseline_time']}s"
                ),
                (
                    "Average Memory Time",
                    f"{metrics['average_memory_time']}s"
                ),
                (
                    "Memories Retrieved",
                    metrics[
                        "total_memories_retrieved"
                    ]
                )
            ])

            if metrics["labeled_cases"] > 0:

                st.subheader(
                    "Root Cause Prediction Accuracy"
                )

                agent_comparison_chart(
                    metrics["baseline_accuracy"],
                    metrics["memory_accuracy"],
                    "Accuracy",
                    percentage=True
                )

                st.caption(
                    "Accuracy is based on supplied "
                    "synthetic test outcomes."
                )

            st.subheader(
                "Average Response Time"
            )

            agent_comparison_chart(
                metrics["average_baseline_time"],
                metrics["average_memory_time"],
                "Seconds"
            )

            st.subheader(
                "Experiment History"
            )

            report = history[
                [
                    "evaluation_id",
                    "order_id",
                    "product_name",
                    "batch_id",
                    "expected_cause",
                    "baseline_cause",
                    "memory_cause",
                    "baseline_correct",
                    "memory_correct",
                    "baseline_time",
                    "memory_time",
                    "memories_retrieved",
                    "created_at"
                ]
            ]

            display_table(report)

            download_csv(
                report,
                "Download Evaluation Results",
                "memory_evaluation.csv"
            )

    # ======================================
    # TAB 3: HINDSIGHT ACTIVITY
    # ======================================

    with logs_tab:

        st.subheader(
            "Hindsight Activity Monitor"
        )

        logs = get_table("memory_logs")

        operations = (
            logs["operation"]
            .astype(str)
            .str.upper()
        )

        statuses = (
            logs["status"]
            .astype(str)
            .str.lower()
        )

        success = statuses.isin(
            ["success", "successful"]
        )

        failed = statuses.isin(
            ["failed", "failure", "error"]
        )

        display_metrics([
            (
                "RETAIN",
                int(
                    (
                        success
                        & (operations == "RETAIN")
                    ).sum()
                )
            ),
            (
                "RECALL",
                int(
                    (
                        success
                        & (operations == "RECALL")
                    ).sum()
                )
            ),
            (
                "REFLECT",
                int(
                    (
                        success
                        & (operations == "REFLECT")
                    ).sum()
                )
            ),
            (
                "Failed Operations",
                int(failed.sum())
            )
        ])

        st.caption(
            "Counts represent logged API operations."
        )

        if not logs.empty:

            operation_counts = (
                logs.groupby(
                    ["operation", "status"]
                )
                .size()
                .reset_index(name="Count")
            )

            fig = px.bar(
                operation_counts,
                x="operation",
                y="Count",
                color="status",
                barmode="group",
                color_discrete_map={
                    "Success": "#14b8a6",
                    "Failed": "#ef4444"
                },
                template="plotly_dark",
                text_auto=True
            )

            fig.update_layout(
                xaxis_title="Memory Operation",
                yaxis_title="API Calls"
            )

            st.plotly_chart(
                style_chart(fig),
                width="stretch"
            )

            operation_filter = st.selectbox(
                "Filter Operations",
                [
                    "All",
                    "RETAIN",
                    "RECALL",
                    "REFLECT"
                ]
            )

            filtered = logs.copy()

            if operation_filter != "All":

                filtered = filtered[
                    filtered["operation"]
                    .astype(str)
                    .str.upper()
                    == operation_filter
                ]

            filtered = filtered.sort_values(
                "log_id",
                ascending=False
            )

            display_table(
                filtered,
                [
                    "log_id",
                    "operation",
                    "details",
                    "status",
                    "created_at"
                ]
            )

            download_csv(
                filtered,
                "Download Hindsight Logs",
                "hindsight_activity.csv"
            )

        else:

            st.caption(
                "No memory activity recorded."
            )


# ==========================================
# PAGE 6: BENCHMARK ANALYTICS
# ==========================================

elif page == "Benchmark Analytics":

    st.header(
        "Benchmark & Business Impact Analytics"
    )

    st.caption(
        "Comparative evaluation using "
        "synthetic return scenarios."
    )

    results = get_benchmark_results()

    if not results.empty:

        results = results.drop_duplicates(
            subset="case_id",
            keep="last"
        )

    metrics = calculate_benchmark_metrics(
        results
    )

    benchmark_tab, business_tab = st.tabs([
        "AI Benchmark",
        "Business Impact"
    ])

    # ======================================
    # TAB 1: AUTOMATED BENCHMARK
    # ======================================

    with benchmark_tab:

        st.subheader(
            "Benchmark Workspace"
        )

        if BENCHMARK_FILE.exists():

            cases = pd.read_csv(
                BENCHMARK_FILE
            )

            display_metrics([
                (
                    "Available Test Cases",
                    len(cases)
                ),
                (
                    "Completed Test Cases",
                    len(results)
                )
            ])

            with st.expander(
                "Benchmark Dataset"
            ):

                display_table(cases)

            case_options = sorted(
                set([
                    min(5, len(cases)),
                    min(10, len(cases)),
                    len(cases)
                ])
            )

            case_options = [
                n for n in case_options
                if n > 0
            ]

        else:

            case_options = [5, 10, 20]

        if case_options:

            number_of_cases = st.selectbox(
                "Number of Test Cases",
                case_options,
                index=len(case_options) - 1
            )

            if st.button(
                "Run Automated Benchmark",
                type="primary"
            ):

                progress = st.progress(0)

                status = st.empty()

                def update_progress(
                    current,
                    total,
                    message
                ):

                    if total > 0:

                        progress.progress(
                            min(
                                current / total,
                                1.0
                            )
                        )

                    status.caption(message)

                try:

                    results = run_benchmark(
                        max_cases=number_of_cases,
                        progress_callback=(
                            update_progress
                        )
                    )

                    metrics = (
                        calculate_benchmark_metrics(
                            results
                        )
                    )

                    st.rerun()

                except Exception as e:

                    show_error(
                        "Benchmark failed",
                        e
                    )

        else:

            st.caption(
                "No available benchmark cases."
            )

        st.divider()

        # ==================================
        # BENCHMARK PERFORMANCE
        # ==================================

        if not metrics:

            st.caption(
                "No completed benchmark results."
            )

        else:

            st.subheader(
                "AI Performance Comparison"
            )

            display_metrics([
                (
                    "Completed Test Cases",
                    metrics["total_cases"]
                ),
                (
                    "Memory OFF Accuracy",
                    format_accuracy(
                        metrics["baseline_accuracy"]
                    )
                ),
                (
                    "Memory ON Accuracy",
                    format_accuracy(
                        metrics["memory_accuracy"]
                    )
                ),
                (
                    "Accuracy Difference",
                    f"{metrics['accuracy_improvement_pp']:+.1f} pp"
                )
            ])

            if BENCHMARK_FILE.exists():

                total_cases = len(
                    pd.read_csv(
                        BENCHMARK_FILE
                    )
                )

                st.caption(
                    f"{metrics['total_cases']} "
                    f"of {total_cases} saved "
                    "benchmark cases completed."
                )

            agent_comparison_chart(
                metrics["baseline_accuracy"],
                metrics["memory_accuracy"],
                "Benchmark Accuracy",
                percentage=True
            )

            # ==============================
            # LEARNING IMPACT
            # ==============================

            st.subheader(
                "Memory Learning Impact"
            )

            display_metrics([
                (
                    "Predictions Improved",
                    metrics["corrected_by_memory"]
                ),
                (
                    "Predictions Worsened",
                    metrics["regressed_with_memory"]
                ),
                (
                    "Memories Retrieved",
                    metrics[
                        "total_memories_retrieved"
                    ]
                )
            ])

            unchanged = (
                metrics["total_cases"]
                - metrics["corrected_by_memory"]
                - metrics["regressed_with_memory"]
            )

            impact_df = pd.DataFrame({
                "Outcome": [
                    "Improved",
                    "Worsened",
                    "Correctness Unchanged"
                ],
                "Cases": [
                    metrics["corrected_by_memory"],
                    metrics["regressed_with_memory"],
                    unchanged
                ]
            })

            fig = px.bar(
                impact_df,
                x="Outcome",
                y="Cases",
                color="Outcome",
                color_discrete_map={
                    "Improved": "#14b8a6",
                    "Worsened": "#ef4444",
                    "Correctness Unchanged":
                        "#64748b"
                },
                template="plotly_dark",
                text_auto=True
            )

            fig.update_layout(
                showlegend=False
            )

            st.plotly_chart(
                style_chart(fig),
                width="stretch"
            )

            # ==============================
            # CUSTOMER FAIRNESS
            # ==============================

            st.divider()

            st.subheader(
                "Customer Fairness Evaluation"
            )

            display_metrics([
                (
                    "False Abuse — Memory OFF",
                    metrics["baseline_false_abuse"]
                ),
                (
                    "False Abuse — Memory ON",
                    metrics["memory_false_abuse"]
                ),
                (
                    "Non-Abuse Test Cases",
                    metrics["non_abuse_cases"]
                )
            ])

            agent_comparison_chart(
                metrics["baseline_false_abuse"],
                metrics["memory_false_abuse"],
                "Incorrect Abuse Predictions"
            )

            st.caption(
                "Confirmed abuse classifications "
                "require human verification. "
                "The current agent restricts "
                "automated abuse predictions."
            )

            # ==============================
            # RESPONSE TIME
            # ==============================

            st.divider()

            st.subheader(
                "Response Time Analysis"
            )

            display_metrics([
                (
                    "Average Memory OFF Time",
                    f"{metrics['average_baseline_time']}s"
                ),
                (
                    "Average Memory ON Time",
                    f"{metrics['average_memory_time']}s"
                )
            ])

            agent_comparison_chart(
                metrics["average_baseline_time"],
                metrics["average_memory_time"],
                "Benchmark Response Time (seconds)"
            )

            # ==============================
            # ROOT CAUSE PERFORMANCE
            # ==============================

            st.divider()

            st.subheader(
                "Performance by Root Cause"
            )

            category_performance = (
                results.groupby("expected_cause")
                .agg(
                    Test_Cases=(
                        "case_id",
                        "count"
                    ),
                    Memory_OFF=(
                        "baseline_correct",
                        "mean"
                    ),
                    Memory_ON=(
                        "memory_correct",
                        "mean"
                    )
                )
                .reset_index()
            )

            category_performance[
                "Memory_OFF"
            ] *= 100

            category_performance[
                "Memory_ON"
            ] *= 100

            category_chart = (
                category_performance.melt(
                    id_vars=[
                        "expected_cause"
                    ],
                    value_vars=[
                        "Memory_OFF",
                        "Memory_ON"
                    ],
                    var_name="Agent",
                    value_name="Accuracy"
                )
            )

            category_chart["Agent"] = (
                category_chart["Agent"]
                .replace({
                    "Memory_OFF": "Memory OFF",
                    "Memory_ON": "Memory ON"
                })
            )

            fig = px.bar(
                category_chart,
                x="expected_cause",
                y="Accuracy",
                color="Agent",
                barmode="group",
                color_discrete_map={
                    "Memory OFF": "#64748b",
                    "Memory ON": "#14b8a6"
                },
                template="plotly_dark",
                text_auto=".0f"
            )

            fig.update_layout(
                yaxis_range=[0, 105],
                xaxis_title="Root Cause",
                yaxis_title="Accuracy (%)"
            )

            st.plotly_chart(
                style_chart(fig),
                width="stretch"
            )

            display_table(
                category_performance.round(2)
            )

            # ==============================
            # IMPROVED INVESTIGATIONS
            # ==============================

            st.subheader(
                "Investigations Improved by Memory"
            )

            corrected = results[
                results[
                    "corrected_by_memory"
                ] == 1
            ]

            if corrected.empty:

                st.caption(
                    "No corrected predictions recorded."
                )

            else:

                display_table(
                    corrected,
                    [
                        "case_id",
                        "product_name",
                        "batch_id",
                        "expected_cause",
                        "baseline_cause",
                        "memory_cause"
                    ]
                )

            with st.expander(
                "Investigations Worsened by Memory"
            ):

                regressions = results[
                    results[
                        "regressed_with_memory"
                    ] == 1
                ]

                display_table(
                    regressions,
                    [
                        "case_id",
                        "product_name",
                        "batch_id",
                        "expected_cause",
                        "baseline_cause",
                        "memory_cause"
                    ]
                )

            # ==============================
            # BENCHMARK RESULTS EXPORT
            # ==============================

            st.divider()

            st.subheader(
                "Complete Benchmark Results"
            )

            display_table(results)

            left, right = st.columns(2)

            with left:

                download_csv(
                    results,
                    "Download Benchmark Results",
                    "benchmark_results.csv"
                )

            with right:

                download_json(
                    metrics,
                    "Download Performance Summary",
                    "benchmark_summary.json"
                )

            st.caption(
                "Synthetic benchmark results "
                "are not real-world validation."
            )

    # ======================================
    # TAB 2: BUSINESS IMPACT
    # ======================================

    with business_tab:

        st.subheader(
            "Business Exposure Analytics"
        )

        latest, flagged = (
            get_flagged_shipments()
        )

        exposure = float(
            flagged["risk_exposure"].sum()
        )

        units = int(
            flagged["quantity"].sum()
        )

        display_metrics([
            (
                "Shipments Flagged",
                len(flagged)
            ),
            (
                "Units Requiring Review",
                units
            ),
            (
                "Flagged Shipment Value",
                currency(exposure)
            )
        ])

        st.caption(
            "Flagged shipment value represents "
            "potential exposure, not confirmed loss."
        )

        if not flagged.empty:

            st.subheader(
                "Flagged Shipment Portfolio"
            )

            display_table(
                flagged,
                [
                    "shipment_id",
                    "product_name",
                    "batch_id",
                    "quantity",
                    "risk_level",
                    "risk_exposure",
                    "recommended_action"
                ]
            )

            exposure_by_product = (
                flagged.groupby(
                    "product_name",
                    as_index=False
                )["risk_exposure"]
                .sum()
            )

            fig = px.bar(
                exposure_by_product,
                x="product_name",
                y="risk_exposure",
                color="risk_exposure",
                color_continuous_scale="Teal",
                template="plotly_dark",
                text_auto=True
            )

            fig.update_layout(
                coloraxis_showscale=False,
                xaxis_title="Product",
                yaxis_title="Flagged Value (₹)"
            )

            st.plotly_chart(
                style_chart(fig),
                width="stretch"
            )

        # ==================================
        # FINANCIAL SIMULATOR
        # ==================================

        st.divider()

        st.subheader(
            "Potential Loss Prevention Simulator"
        )

        st.caption(
            "Adjust business assumptions to "
            "estimate potential financial impact."
        )

        c1, c2 = st.columns(2)

        with c1:

            expected_defect_rate = st.slider(
                "Assumed Defect Rate (%)",
                min_value=0,
                max_value=100,
                value=10
            )

            loss_per_unit = st.number_input(
                "Assumed Return Cost per Unit (₹)",
                min_value=0.0,
                value=500.0,
                step=50.0
            )

        with c2:

            prevention_rate = st.slider(
                "Assumed Prevention Effectiveness (%)",
                min_value=0,
                max_value=100,
                value=70
            )

            inspection_cost = st.number_input(
                "Inspection Cost per Unit (₹)",
                min_value=0.0,
                value=20.0,
                step=5.0
            )

        expected_returns = (
            units
            * expected_defect_rate
            / 100
        )

        prevented_returns = (
            expected_returns
            * prevention_rate
            / 100
        )

        gross_savings = (
            prevented_returns
            * loss_per_unit
        )

        total_inspection_cost = (
            units
            * inspection_cost
        )

        net_savings = (
            gross_savings
            - total_inspection_cost
        )

        display_metrics([
            (
                "Estimated Prevented Returns",
                f"{prevented_returns:.1f}"
            ),
            (
                "Estimated Gross Savings",
                currency(gross_savings)
            ),
            (
                "Total Inspection Cost",
                currency(
                    total_inspection_cost
                )
            ),
            (
                "Estimated Net Savings",
                currency(net_savings)
            )
        ])

        # ==================================
        # FINANCIAL IMPACT CHART
        # ==================================

        financial_data = pd.DataFrame({
            "Category": [
                "Gross Potential Savings",
                "Inspection Cost",
                "Net Potential Savings"
            ],
            "Amount": [
                gross_savings,
                total_inspection_cost,
                net_savings
            ]
        })

        fig = px.bar(
            financial_data,
            x="Category",
            y="Amount",
            color="Category",
            color_discrete_map={
                "Gross Potential Savings":
                    "#14b8a6",
                "Inspection Cost":
                    "#f59e0b",
                "Net Potential Savings":
                    (
                        "#5eead4"
                        if net_savings >= 0
                        else "#ef4444"
                    )
            },
            template="plotly_dark",
            text_auto=".0f"
        )

        fig.update_layout(
            showlegend=False,
            xaxis_title="",
            yaxis_title="Amount (₹)"
        )

        st.plotly_chart(
            style_chart(fig),
            width="stretch"
        )

        # ==================================
        # BREAK-EVEN ANALYSIS
        # ==================================

        st.subheader(
            "Inspection Break-even Analysis"
        )

        if (
            loss_per_unit > 0
            and prevention_rate > 0
        ):

            break_even_rate = (
                inspection_cost
                /
                (
                    loss_per_unit
                    * prevention_rate
                    / 100
                )
                * 100
            )

            st.metric(
                "Break-even Defect Rate",
                f"{break_even_rate:.2f}%"
            )

            if break_even_rate > 100:

                st.caption(
                    "Break-even is not achievable "
                    "under the selected assumptions."
                )

        else:

            break_even_rate = None

            st.caption(
                "Break-even is unavailable with "
                "zero return cost or prevention."
            )

        # ==================================
        # BUSINESS IMPACT EXPORT
        # ==================================

        business_report = {
            "report_type":
                "Hypothetical financial simulation",

            "flagged_shipments":
                len(flagged),

            "units_requiring_review":
                units,

            "flagged_shipment_value":
                exposure,

            "assumed_defect_rate":
                expected_defect_rate,

            "assumed_return_cost_per_unit":
                loss_per_unit,

            "assumed_prevention_effectiveness":
                prevention_rate,

            "assumed_inspection_cost_per_unit":
                inspection_cost,

            "expected_returns":
                expected_returns,

            "estimated_prevented_returns":
                prevented_returns,

            "estimated_gross_savings":
                gross_savings,

            "estimated_inspection_cost":
                total_inspection_cost,

            "estimated_net_savings":
                net_savings,

            "break_even_defect_rate":
                break_even_rate
        }

        download_json(
            business_report,
            "Download Business Impact Report",
            "business_impact_report.json"
        )

        st.caption(
            "Financial estimates are scenario-based "
            "simulations, not realized savings."
        )


# ==========================================
# APPLICATION FOOTER
# ==========================================

st.divider()

st.caption(
    "ReturnShield AI | Powered by Hindsight "
    "& Groq | Intelligent Return Management"
)
