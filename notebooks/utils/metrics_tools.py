from icecream import ic
import datetime
from typing import Dict, List

import numpy as np
import pandas as pd


# Funtion for Peak Weighting
def Peak_Weighting_SS(EOPR_Timeband: str) -> int:
    peak = ["PMP", "AMP"]
    off = ["DAY", "SAT", "SUN"]
    if EOPR_Timeband in peak:
        PKW = 3
    elif EOPR_Timeband in off:
        PKW = 1
    else:
        PKW = 0
    return PKW


def create_soss_df(
    SO_df: pd.DataFrame,
    SS_df: pd.DataFrame,
    additional_ss_cols: [],
) -> pd.DataFrame:
    # Only keeping columns needed for calculations from Service Summary (SS)
    columns = [
        "Month",
        "Year",
        "Service_Date",
        "Service_Id",
        "EOPR_Timeband",
        "DT_Distance",
        # "EOPR_reliability_obs_successful",
        # "EOPR_reliability_obs",
        # "EOPR_punctuality_obs_successful",
        # "EOPR_punctuality_obs",
        "Parent_Route",
    ] + additional_ss_cols

    missing_date_cols = any([c not in list(SS_df.columns) for c in ["Month", "Year"]])
    if missing_date_cols:
        SS_df["Month"] = SS_df.Service_Date.dt.month
        SS_df["Year"] = SS_df.Service_Date.dt.year

    SS_df = SS_df[columns].copy()

    # joining both dataframe but keeping ALL records from Services Observations (SO)
    SOSS_df = pd.merge(SO_df, SS_df, on=["Service_Id", "Service_Date"], how="left")

    return SOSS_df


def calculate_core_metrics(
    SOSS_df: pd.DataFrame,
    agg_levels: List,
    filter_cancel: bool,
    cols_to_preserve_in_ss: list = [],
) -> pd.DataFrame:

    SOSS_df = SOSS_df.copy()
    
    # Scheduled reliabilty points - available MR4 and MR5 Scheduled reliability points are the same
    SOSS_df["MR5_Reliability_Point_Scheduled"] = np.where(
        ~(SOSS_df["DT_Arrival_Time"].isna()) | ~(SOSS_df["DT_Departure_Time"].isna()),
        1,
        0,
    )

    # Delivered reliabilty points - available MR4 and MR5 Scheduled reliability points
    SOSS_df["MR5_Reliability_Point_Delivered"] = np.where(
        (SOSS_df["MR5_Reliability_Point_Scheduled"] == 1)
        & (
            ~(SOSS_df["AT_Arrival_Time"].isna())
            | ~(SOSS_df["AT_Departure_Time"].isna())
        ),
        1,
        0,
    )

    # MR5_Punctuality_Point_Operated = looking at successful points only ! different to MR4
    SOSS_df["MR5_Punctuality_Point_Operated"] = np.where(
        (SOSS_df["MR5_Reliability_Point_Delivered"] == 1)
        & (SOSS_df["OPR_Punctuality_Point"] == 1),
        1,
        0,
    )

    # checking for lateness
    # if service late, MR5_Late = 1
    late_time = datetime.timedelta(minutes=4, seconds=59)
    SOSS_df["MR5_Late"] = np.where(
        (SOSS_df["MR5_Punctuality_Point_Operated"] == 1)
        & ((SOSS_df["AT_Arrival_Time"] - SOSS_df["DT_Arrival_Time"]) > late_time),
        1,
        0,
    )

    # checking for extra late - NOT USED
    late_late_time = datetime.timedelta(minutes=9, seconds=59)
    SOSS_df["MR5_Late_10"] = np.where(
        (SOSS_df["MR5_Punctuality_Point_Operated"] == 1)
        & ((SOSS_df["AT_Arrival_Time"] - SOSS_df["DT_Arrival_Time"]) > late_late_time),
        1,
        0,
    )

    # if service early, MR5_Early = 1, if AT 59 secs EARLIER than DT
    early_time = datetime.timedelta(minutes=0, seconds=59)
    SOSS_df["MR5_Early"] = np.where(
        (SOSS_df["MR5_Punctuality_Point_Operated"] == 1)
        & ((SOSS_df["DT_Departure_Time"] - SOSS_df["AT_Departure_Time"]) > early_time),
        1,
        0,
    )

    # if service on time (not late or early), MR5_Punctuality_Point_Operated = 1
    SOSS_df["MR5_Punctuality_Point_OnTime"] = np.where(
        (SOSS_df["MR5_Punctuality_Point_Operated"] == 1)
        & (SOSS_df["MR5_Early"] == 0)
        & (SOSS_df["MR5_Late"] == 0),
        1,
        0,
    )

    missing_date_cols = any([c not in list(SOSS_df.columns) for c in ["Month", "Year"]])
    if missing_date_cols:
        SOSS_df["Month"] = SOSS_df.Date.dt.month
        SOSS_df["Year"] = SOSS_df.Date.dt.year

    agg_dict = {
        "Month": "first",
        "Year": "first",
        "Route_Id": "first",
        "MR5_Reliability_Point_Delivered": "sum",
        "MR5_Reliability_Point_Scheduled": "sum",
        "MR5_Punctuality_Point_OnTime": "sum",
        "MR5_Punctuality_Point_Operated": "sum",
        "EOPR_Timeband": "first",
        "DT_Distance": "max",
    }

    keep_cols = [
        # "Service_Date",
        "Service_Id",
        # "Parent_Route",
        "Month",
        "Year",
        "Route_Id",
        "MR5_Reliability_Point_Delivered",
        "MR5_Reliability_Point_Scheduled",
        "MR5_Punctuality_Point_OnTime",
        "MR5_Punctuality_Point_Operated",
        "EOPR_Timeband",
        "DT_Distance",
    ]
    
    if 'Line' in list(SOSS_df.columns):
        agg_dict['Line'] = 'first'
        keep_cols = keep_cols + ['Date', 'Line']
        group_cols = ['Date', 'Service_Id']
    else:
        agg_dict['Parent_Route'] = 'first'
        keep_cols = keep_cols + ['Service_Date', 'Parent_Route']
        group_cols = ['Service_Date', 'Service_Id']


    for col in cols_to_preserve_in_ss:
        if col in list(SOSS_df.columns):
            agg_dict[col] = 'first'
            keep_cols = keep_cols + [col]
        

    SOSS_df_summary = (
        SOSS_df[keep_cols]
        .groupby(by=group_cols)
        .agg(agg_dict)
    )

    SOSS_df_summary = SOSS_df_summary.reset_index()

    if filter_cancel:
        SOSS_df_summary["MR5_Cancelled_Service"] = np.where(
            (SOSS_df_summary["MR5_Reliability_Point_Delivered"] == 0), 1, 0
        )
        SOSS_df_summary = SOSS_df_summary[SOSS_df_summary.MR5_Cancelled_Service == 0]

    # Applying PKW numbers to EOPR_Timeband SOSS_df_summary
    if 'PKW' not in list(SOSS_df.columns):
        print('not in list')
        SOSS_df_summary["PKW"] = SOSS_df_summary.EOPR_Timeband.map(Peak_Weighting_SS)
    else:
        print('in list')

    print(SOSS_df_summary.columns)

    def pkw_col_preserved(df=SOSS_df_summary):
        cols = df.columns
        if 'pkw' in cols:
            return 'pkw'
        if 'PKW' in cols:
            return 'PKW'
        
    # pkw_col_preserved = list(filter(
    #     lambda c: ('pkw' in c) or ('PKW' in c),
    #     cols_to_preserve_in_ss
    # ))[0]

    pkw_col_preserved = pkw_col_preserved(SOSS_df_summary)
    ic(pkw_col_preserved)
    SOSS_df_summary = SOSS_df_summary.rename(columns={pkw_col_preserved: f'{pkw_col_preserved}_preserved'})
    PEAK_WEIGHTING_MAP = {
        "AMP": 3,
        "PMP": 3,
        "DAY": 1,
        "SAT": 1,
        "SUN": 1,
    }
    
    SOSS_df_summary['PKW_oldcalc'] = SOSS_df_summary['EOPR_Timeband'].map(lambda tb: PEAK_WEIGHTING_MAP.get(tb, 1))
    if pkw_col_preserved:
        ic()
        SOSS_df_summary["PKW"] = np.where(
            SOSS_df_summary[f'{pkw_col_preserved}_preserved'].isna(),
            SOSS_df_summary["PKW_oldcalc"],
            SOSS_df_summary[f'{pkw_col_preserved}_preserved']
        )

    ic()
    # Changing this to not have the 70/30 split
    SOSS_df_summary["MR5_Reliability_Credits_Scheduled"] = (
        SOSS_df_summary["PKW"] * SOSS_df_summary["DT_Distance"]
    )

    # RELIABILITY CREDITS
    ## rel credits = (rel points delivered / rel points schedules) * peak weight * service distance
    SOSS_df_summary["MR5_Reliability_Credits_Delivered"] = (
        (
            SOSS_df_summary["MR5_Reliability_Point_Delivered"]
            / SOSS_df_summary["MR5_Reliability_Point_Scheduled"]
        )
        * SOSS_df_summary["PKW"]
        * SOSS_df_summary["DT_Distance"]
    )

    SOSS_df_summary["MR5_Reliability_Credits_Lost"] = (
        SOSS_df_summary["MR5_Reliability_Credits_Scheduled"]
        - SOSS_df_summary["MR5_Reliability_Credits_Delivered"]
    )

    # PUNCTUALITY CREDITS
    SOSS_df_summary["MR5_Punctuality_Credits_Operated"] = np.where(
        SOSS_df_summary["MR5_Punctuality_Point_Operated"] > 0,
        (SOSS_df_summary["PKW"] * SOSS_df_summary["DT_Distance"]),
        0,
    )

    ## credits delivered
    SOSS_df_summary["MR5_Punctuality_Credits_Delivered"] = (
        (
            SOSS_df_summary["MR5_Punctuality_Point_OnTime"]
            / SOSS_df_summary["MR5_Punctuality_Point_Operated"]
        )
        * SOSS_df_summary["PKW"]
        * SOSS_df_summary["DT_Distance"]
    )

    ## credits lost
    SOSS_df_summary["MR5_Punctuality_Credits_Lost"] = (
        SOSS_df_summary["MR5_Punctuality_Credits_Operated"]
        - SOSS_df_summary["MR5_Punctuality_Credits_Delivered"]
    )

    agg_dict = {
        "MR5_Reliability_Point_Delivered": "sum",
        "MR5_Reliability_Point_Scheduled": "sum",
        "MR5_Punctuality_Point_OnTime": "sum",
        "MR5_Punctuality_Point_Operated": "sum",
        "MR5_Reliability_Credits_Scheduled": "sum",
        "MR5_Reliability_Credits_Delivered": "sum",
        "MR5_Reliability_Credits_Lost": "sum",
        "MR5_Punctuality_Credits_Operated": "sum",
        "MR5_Punctuality_Credits_Delivered": "sum",
        "MR5_Punctuality_Credits_Lost": "sum",
        # 'Service_Id': 'count',
    }

    if "Service_Id" not in agg_levels:
        agg_dict["Service_Id"] = "count"

    agg_col_list = [
        # 'Month',
        # 'Service_Date',
        # agg_level,
        "Service_Id",
        "MR5_Reliability_Point_Delivered",
        "MR5_Reliability_Point_Scheduled",
        "MR5_Punctuality_Point_OnTime",
        "MR5_Punctuality_Point_Operated",
        "MR5_Reliability_Credits_Scheduled",
        "MR5_Reliability_Credits_Delivered",
        "MR5_Reliability_Credits_Lost",
        "MR5_Punctuality_Credits_Operated",
        "MR5_Punctuality_Credits_Delivered",
        "MR5_Punctuality_Credits_Lost",
    ] + agg_levels

    agg_col_list = list(set(agg_col_list))

    SOSS_df_monthly = SOSS_df_summary[agg_col_list].groupby(by=agg_levels).agg(agg_dict)

    return SOSS_df_monthly


# credits
def calculate_core_metrics_mr4(
        SOSS_df: pd.DataFrame,
        agg_levels: list,
        preserve_cols: list = [], # used to keep pkw_new for post-jul24 calculations
):
    # MR4 Available Reliability Service Observations
    SOSS_df["MR4_EOPR_Reliability_Available"] = (
        SOSS_df["DT_Arrival_Time"].notna() | SOSS_df["DT_Departure_Time"].notna()
    ).astype(int)

    # MR4 Succcessful Reiliability Service Observations
    SOSS_df["MR4_EOPR_Reliability_Successful"] = (
        (SOSS_df["MR4_EOPR_Reliability_Available"] == 1)
        & ((SOSS_df["AT_Arrival_Time"].notna()) | (SOSS_df["AT_Departure_Time"].notna()))
    ).astype(int)

    # MR4 Available punctuality points
    SOSS_df["MR4_EOPR_Punctuality_Available"] = (
        (SOSS_df["MR4_EOPR_Reliability_Available"] == 1)
        & (SOSS_df["OPR_Punctuality_Point"] == 1)
    ).astype(int)

    # if service late, Late_dest = 1
    late_time = datetime.timedelta(minutes=4, seconds=59)

    SOSS_df["MR4_Late"] = (
        (SOSS_df["MR4_EOPR_Punctuality_Available"] == 1)
        & ((SOSS_df["AT_Arrival_Time"] - SOSS_df["DT_Arrival_Time"]) > late_time)
    ).astype(int)

    late_late_time = datetime.timedelta(minutes=9, seconds=59)

    SOSS_df["MR4_Late_Late"] = (
        (SOSS_df["MR4_EOPR_Punctuality_Available"] == 1)
        & ((SOSS_df["AT_Arrival_Time"] - SOSS_df["DT_Arrival_Time"]) > late_late_time)
    ).astype(int)

    # if service early, Early = 1, if AT 59 secs EARLIER than DT
    early_time = datetime.timedelta(minutes=0, seconds=59)

    SOSS_df["MR4_Early"] = (
        (SOSS_df["MR4_EOPR_Punctuality_Available"] == 1)
        & ((SOSS_df["DT_Departure_Time"] - SOSS_df["AT_Departure_Time"]) > early_time)
    ).astype(int)

    # if service on time (i.e. successful), MR4_Successful_EOPR_Punctuality_SO = 1
    SOSS_df["MR4_EOPR_Punctuality_Successful"] = (
        (SOSS_df["MR4_EOPR_Reliability_Available"] == 1)
        & (SOSS_df["OPR_Punctuality_Point"] == 1)
        & (SOSS_df["MR4_EOPR_Reliability_Successful"] == 1)
        & (SOSS_df["MR4_Early"] == 0)
        & (SOSS_df["MR4_Late"] == 0)
    ).astype(int)

        # rules for aggregation
    SERVICE_AGG_RULES = {
        "MR4_EOPR_Reliability_Successful": "sum",
        "MR4_EOPR_Reliability_Available": "sum",
        "MR4_EOPR_Punctuality_Successful": "sum",
        "MR4_EOPR_Punctuality_Available": "sum",
        "MR4_Late": "sum",
        "MR4_Late_Late": "sum",
        "MR4_Early": "sum",
    }

    # columns to preserve with 'first' aggregation
    PRESERVE_COLS = [
        "EOPR_Timeband",
        "DT_Distance",
        # "EOPR_reliability_obs_successful",
        # "EOPR_reliability_obs",
        # "EOPR_punctuality_obs_successful",
        # "EOPR_punctuality_obs",
        "Parent_Route"
    ] + preserve_cols

    # build complete aggregation dictionary
    agg_dict = {**SERVICE_AGG_RULES, **{col: "first" for col in PRESERVE_COLS}}

    # columns to group by
    GROUPING_COLS = ["Service_Date", "Service_Id"]

    # all columns to keep in the dataframe before grouping and aggregation
    keep_cols = GROUPING_COLS + list(agg_dict.keys())

    # aggregate data to service level
    SOSS_df_summary = SOSS_df[keep_cols].groupby(by=GROUPING_COLS).agg(agg_dict)

    PEAK_WEIGHTING_MAP = {
        "AMP": 3,
        "PMP": 3,
        "DAY": 1,
        "SAT": 1,
        "SUN": 1,
    }

    # map EOPR_Timeband to peak weighting, with a default of 0
    SOSS_df_summary["PKW"] = SOSS_df_summary["EOPR_Timeband"].map(
        lambda tb: PEAK_WEIGHTING_MAP.get(tb, 0)
    )

    if "pkw_new" in preserve_cols:
        print('pkw_new_preserved')
        SOSS_df_summary["PKW"] = np.where(
            SOSS_df_summary["pkw_new"].notna(),
            SOSS_df_summary["pkw_new"],
            SOSS_df_summary["PKW"]
        )

    SOSS_df_summary["MR4_Reliability_Credits_Scheduled"] = (
        0.7 * SOSS_df_summary["PKW"] * SOSS_df_summary["DT_Distance"]
    )

    SOSS_df_summary["MR4_Reliability_Credits_Delivered"] = (
        0.7
        * (
            SOSS_df_summary["MR4_EOPR_Reliability_Successful"]
            / SOSS_df_summary["MR4_EOPR_Reliability_Available"]
        )
        * SOSS_df_summary["PKW"]
        * SOSS_df_summary["DT_Distance"]
    )

    SOSS_df_summary["MR4_Reliability_Credits_Lost"] = (
        SOSS_df_summary["MR4_Reliability_Credits_Scheduled"]
        - SOSS_df_summary["MR4_Reliability_Credits_Delivered"]
    )

    SOSS_df_summary["MR4_Punctuality_Credits_Operated"] = (
        0.3 * SOSS_df_summary["PKW"] * SOSS_df_summary["DT_Distance"]
    )

    SOSS_df_summary["MR4_Punctuality_Credits_Delivered"] = (
        0.3
        * (
            SOSS_df_summary["MR4_EOPR_Punctuality_Successful"]
            / SOSS_df_summary["MR4_EOPR_Punctuality_Available"]
        )
        * SOSS_df_summary["PKW"]
        * SOSS_df_summary["DT_Distance"]
    )

    SOSS_df_summary["MR4_Punctuality_Credits_Lost"] = (
        SOSS_df_summary["MR4_Punctuality_Credits_Operated"]
        - SOSS_df_summary["MR4_Punctuality_Credits_Delivered"]
    )


    SOSS_df_summary = SOSS_df_summary.reset_index()

    SOSS_df_summary["Month"] = SOSS_df_summary["Service_Date"].copy().dt.to_period("M")

    GROUPING_COLS = ["Month"]

    sum_cols = list(
        set(SOSS_df_summary.columns)
        - {"DT_Distance", "EOPR_Timeband", "PKW", "Service_Date", "Service_Id"}
    )

    SOSS_df_EOPR_monthly = SOSS_df_summary[sum_cols].groupby(by=GROUPING_COLS).sum()

    return SOSS_df_EOPR_monthly

# points
def calculate_core_metrics_PPM_MR4(
    SS_df: pd.DataFrame,
    agg_levels: list = ["Month"],
) -> pd.DataFrame:

    # "Month"
    SS_df["Month"] = SS_df["Service_Date"].copy().dt.to_period("M")
    
    # "Scheduled_Service"
    SS_df["Scheduled_Service"] = (
        (SS_df["TT_Origin"] == SS_df["DT_Origin"])
        | (SS_df["TT_Destination"] == SS_df["DT_Destination"])
    ).astype(int)

    # "TT_Short"
    ## Looking at if short is at origin
    SS_df["TT_Short_Origin"] = (
        (SS_df["TT_Origin"] == SS_df["DT_Origin"])
        & (SS_df["TT_Origin"] != SS_df["AT_Origin"])
    ).astype(int)

    # "Bypass"
    ## Creating column with ALL bypasses
    SS_df["Bypass"] = (
        (SS_df["Scheduled_Service"] == 1)
        & (SS_df["TT_Short"] == 0)
        & (SS_df["TT_Cancelled"] == 0)
        & (SS_df["TT_Loop_Code"] == SS_df["DT_Loop_Code"])
        & (SS_df["TT_Loop_Code"] != SS_df["AT_Loop_Code"])
    ).astype(int)

    # ROPP-data bypasses
    SS_df["Bypass_ROPP"] = (SS_df["Unplanned_Loop_Bypass_Count"] >= 1).astype(int)

    # Combined bypasses
    SS_df["Bypass"] = (
        (SS_df["Bypass"] == 1) | (SS_df["Bypass_ROPP"] == 1)
    ).astype(int)

    # Creating column with ONLY City Loop bypasses
    SS_df["Bypass_X"] = (
        (SS_df["Bypass"] == 1) & (SS_df["TT_Loop_Code"] == "LX")
    ).astype(int)

    # Creating column with ONLY Westona Loop bypasses
    SS_df["Bypass_W"] = (
        (SS_df["Bypass"] == 1) & (SS_df["TT_Loop_Code"] == "DW")
    ).astype(int)

    # ROPP MCE bypass
    SS_df["Bypass_X"] = np.where(
        (SS_df["Unplanned_Loop_Bypass_Count"] > 0)
        & (SS_df["TT_Loop_Code"] == "LX"),
        1,
        SS_df["Bypass_X"],
    )

    # ROPP westona bypass
    SS_df["Bypass_W"] = np.where(
        (SS_df["Unplanned_Loop_Bypass_Count"] > 0)
        & (SS_df["TT_Loop_Code"] == "DW"),
        1,
        SS_df["Bypass_W"],
    )

    SS_df["Bypass_Both"] = (
        (SS_df["Bypass"] == 1)
        & (SS_df["TT_Loop_Code"] == "LW")
        & (SS_df["AT_Loop_Code"] == "DX")
    ).astype(int)


    SS_df["Bypass"] = (
        SS_df["Bypass_Both"] | SS_df["Bypass"] | SS_df["Bypass_ROPP"]
    ).astype(int)

    # num scheduled loop services
    ## westona
    SS_df["Westona_Loop_Scheduled"] = (
        (SS_df["Scheduled_Service"] == 1) & (SS_df["TT_Loop_Code"] == "DW")
    ).astype(int)

    SS_df["City_Loop_Scheduled"] = (
        (SS_df["Scheduled_Service"] == 1) & (SS_df["TT_Loop_Code"] == "LX")
    ).astype(int)
    
    ## Looking at if short is at destination
    SS_df["TT_Short_Dest"] = (
        (SS_df["TT_Destination"] == SS_df["DT_Destination"])
        & (SS_df["TT_Destination"] != SS_df["AT_Destination"])
    ).astype(int)

    ## Looking at if short is at origin or destination
    SS_df["TT_Short"] = (
        ((SS_df["TT_Short_Origin"] == 1) | (SS_df["TT_Short_Dest"] == 1))
        & (SS_df["TT_Cancelled"] == 0)
    ).astype(int)
    
    # "Scheduled_at_dest"
    SS_df["Scheduled_at_dest"] = (
        (SS_df["Scheduled_Service"] == 1)
        & (SS_df["TT_Destination"] == SS_df["AT_Destination"])
    ).astype(int)
    
    # "On_Time"
    late_time = datetime.timedelta(minutes=4, seconds=59)
    SS_df["Late_dest"] = (
        (SS_df["Scheduled_at_dest"] == 1)
        & ((SS_df["AT_Arrival_Time"] - SS_df["DT_Arrival_Time"]) > late_time)
    ).astype(int)

    SS_df["On_Time"] = (
        (SS_df["Scheduled_at_dest"] == 1) & (SS_df["Late_dest"] == 0)
    ).astype(int)


    SUM_COLS = [
        "On_Time",
        "Scheduled_at_dest",
        "TT_Short",
        "Bypass",
        
    ]
    # Aggregation
    punct_res = (
        SS_df[agg_levels+["On_Time", "Scheduled_at_dest"]].groupby(by=agg_levels).sum()
    )
    punct_res = punct_res.reset_index()

    return punct_res


# MR5
def calculate_core_metrics_ppm(
    SOSS_df: pd.DataFrame, agg_levels: List, filter_cancel: bool
) -> pd.DataFrame:

    SOSS_df = SOSS_df.copy()
    
    # Scheduled reliabilty points - available MR4 and MR5 Scheduled reliability points are the same
    SOSS_df["MR5_Reliability_Point_Scheduled"] = np.where(
        ~(SOSS_df["DT_Arrival_Time"].isna()) | ~(SOSS_df["DT_Departure_Time"].isna()),
        1,
        0,
    )

    # Delivered reliabilty points - available MR4 and MR5 Scheduled reliability points
    SOSS_df["MR5_Reliability_Point_Delivered"] = np.where(
        (SOSS_df["MR5_Reliability_Point_Scheduled"] == 1)
        & (
            ~(SOSS_df["AT_Arrival_Time"].isna())
            | ~(SOSS_df["AT_Departure_Time"].isna())
        ),
        1,
        0,
    )

    # MR5_Punctuality_Point_Operated = looking at successful points only ! different to MR4
    SOSS_df["MR5_Punctuality_Point_Operated"] = np.where(
        (SOSS_df["MR5_Reliability_Point_Delivered"] == 1)
        & (SOSS_df["OPR_Punctuality_Point"] == 1),
        1,
        0,
    )

    # checking for lateness
    # if service late, MR5_Late = 1
    late_time = datetime.timedelta(minutes=4, seconds=59)
    SOSS_df["MR5_Late"] = np.where(
        (SOSS_df["MR5_Punctuality_Point_Operated"] == 1)
        & ((SOSS_df["AT_Arrival_Time"] - SOSS_df["DT_Arrival_Time"]) > late_time),
        1,
        0,
    )

    # checking for extra late - NOT USED
    late_late_time = datetime.timedelta(minutes=9, seconds=59)
    SOSS_df["MR5_Late_10"] = np.where(
        (SOSS_df["MR5_Punctuality_Point_Operated"] == 1)
        & ((SOSS_df["AT_Arrival_Time"] - SOSS_df["DT_Arrival_Time"]) > late_late_time),
        1,
        0,
    )

    # if service early, MR5_Early = 1, if AT 59 secs EARLIER than DT
    early_time = datetime.timedelta(minutes=0, seconds=59)
    SOSS_df["MR5_Early"] = np.where(
        (SOSS_df["MR5_Punctuality_Point_Operated"] == 1)
        & ((SOSS_df["DT_Departure_Time"] - SOSS_df["AT_Departure_Time"]) > early_time),
        1,
        0,
    )

    # if service on time (not late or early), MR5_Punctuality_Point_Operated = 1
    SOSS_df["MR5_Punctuality_Point_OnTime"] = np.where(
        (SOSS_df["MR5_Punctuality_Point_Operated"] == 1)
        & (SOSS_df["MR5_Early"] == 0)
        & (SOSS_df["MR5_Late"] == 0),
        1,
        0,
    )

    missing_date_cols = any([c not in list(SOSS_df.columns) for c in ["Month", "Year"]])
    if missing_date_cols:
        SOSS_df["Month"] = SOSS_df.Date.dt.month
        SOSS_df["Year"] = SOSS_df.Date.dt.year

    agg_dict = {
        "Month": "first",
        "Year": "first",
        "Route_Id": "first",
        "MR5_Reliability_Point_Delivered": "sum",
        "MR5_Reliability_Point_Scheduled": "sum",
        "MR5_Punctuality_Point_OnTime": "sum",
        "MR5_Punctuality_Point_Operated": "sum",
        "EOPR_Timeband": "first",
        "DT_Distance": "max",
    }

    keep_cols = [
        # "Service_Date",
        "Service_Id",
        # "Parent_Route",
        "Month",
        "Year",
        "Route_Id",
        "MR5_Reliability_Point_Delivered",
        "MR5_Reliability_Point_Scheduled",
        "MR5_Punctuality_Point_OnTime",
        "MR5_Punctuality_Point_Operated",
        "EOPR_Timeband",
        "DT_Distance",
    ]
    
    if 'Line' in list(SOSS_df.columns):
        agg_dict['Line'] = 'first'
        keep_cols = keep_cols + ['Date', 'Line']
        group_cols = ['Date', 'Service_Id']
    else:
        agg_dict['Parent_Route'] = 'first'
        keep_cols = keep_cols + ['Service_Date', 'Parent_Route']
        group_cols = ['Service_Date', 'Service_Id']

    if 'PKW' in list(SOSS_df.columns):
        print('has pkw')
        agg_dict['PKW'] = 'first'
        keep_cols = keep_cols + ['PKW']
        

    SOSS_df_summary = (
        SOSS_df[keep_cols]
        .groupby(by=group_cols)
        .agg(agg_dict)
    )

    SOSS_df_summary = SOSS_df_summary.reset_index()

    if filter_cancel:
        SOSS_df_summary["MR5_Cancelled_Service"] = np.where(
            (SOSS_df_summary["MR5_Reliability_Point_Delivered"] == 0), 1, 0
        )
        SOSS_df_summary = SOSS_df_summary[SOSS_df_summary.MR5_Cancelled_Service == 0]

    agg_dict = {
        "MR5_Reliability_Point_Delivered": "sum",
        "MR5_Reliability_Point_Scheduled": "sum",
        "MR5_Punctuality_Point_OnTime": "sum",
        "MR5_Punctuality_Point_Operated": "sum",
    }

    if "Service_Id" not in agg_levels:
        agg_dict["Service_Id"] = "count"

    agg_col_list = [
        # 'Month',
        # 'Service_Date',
        # agg_level,
        "Service_Id",
        "MR5_Reliability_Point_Delivered",
        "MR5_Reliability_Point_Scheduled",
        "MR5_Punctuality_Point_OnTime",
        "MR5_Punctuality_Point_Operated",
    ] + agg_levels

    agg_col_list = list(set(agg_col_list))

    SOSS_df_monthly = SOSS_df_summary[agg_col_list].groupby(by=agg_levels).agg(agg_dict)

    return SOSS_df_monthly

def calculate_metrics_multiple(
    SOSS_df: pd.DataFrame,
    degraded_days_dict: Dict,
    agg_levels: List = ["Month"],
    filter_cancel: bool = True,
    debug_return_soss: bool = False,
) -> Dict:
    ret_dict = {}
    for threshold, degraded_days in degraded_days_dict.items():
        SOSS_df_c = SOSS_df.copy()

        SOSS_df_c = SOSS_df_c.join(
            degraded_days.set_index(["Service_Date", "Parent_Route"])["degraded"],
            on=["Service_Date", "Parent_Route"],
        )
        SOSS_df_c["degraded"] = SOSS_df_c["degraded"].fillna(0)

        SOSS_df_weekday_d = SOSS_df_c[
            (SOSS_df_c["weekday"] == 1) & (SOSS_df_c["degraded"] == 1)
        ].copy()  # weekday, degraded

        SOSS_df_weekday_nd = SOSS_df_c[
            (SOSS_df_c["weekday"] == 1) & (SOSS_df_c["degraded"] == 0)
        ].copy()  # weekday, non-degraded

        SOSS_df_weekendph = SOSS_df_c[
            (SOSS_df_c["weekend"] == 1) | (SOSS_df_c["holiday"] == 1)
        ].copy()  # weekend & holiday

        if debug_return_soss:
            SOSS_df_weekday_d["day_class"] = "Weekday, degraded"
            SOSS_df_weekday_nd["day_class"] = "Weekday, non-degraded"
            SOSS_df_weekendph["day_class"] = "Weekend & public holiday"
            return pd.concat([SOSS_df_weekday_d, SOSS_df_weekday_nd, SOSS_df_weekendph])

        weekday_degraded_metrics = calculate_core_metrics(
            SOSS_df_weekday_d, agg_levels, filter_cancel
        )
        weekday_degraded_metrics["day_class"] = "Weekday, degraded"

        weekday_non_degraded_metrics = calculate_core_metrics(
            SOSS_df_weekday_nd, agg_levels, filter_cancel
        )
        weekday_non_degraded_metrics["day_class"] = "Weekday, non-degraded"

        weekendph_metrics = calculate_core_metrics(
            SOSS_df_weekendph, agg_levels, filter_cancel
        )
        weekendph_metrics["day_class"] = "Weekend & public holiday"

        metrics = pd.concat(
            [weekday_degraded_metrics, weekday_non_degraded_metrics, weekendph_metrics]
        )
        ret_dict[threshold] = metrics

    return ret_dict


def classify_days(
    df: pd.DataFrame,
    holidays: pd.DataFrame,
    collapse_col: bool = False,
) -> pd.DataFrame:
    is_weekend = {
        "Saturday": 1,
        "Sunday": 1,
    }

    df = df.copy()

    # if 'Service_Date' not in columns, reset index
    if "Service_Date" not in list(df.columns):
        df = df.reset_index()

    # weekends
    df["weekend"] = df.Service_Date.dt.day_name().map(lambda d: is_weekend.get(d, 0))

    # weekdays
    df["weekday"] = np.where(df["weekend"] == 0, 1, 0)

    if "Jurisdiction" in list(holidays.columns):
        # convert to datetime objects
        holidays["Date"] = pd.to_datetime(holidays["Date"], format="%Y%m%d")

        # take victorian holidays
        holidays = holidays[holidays["Jurisdiction"] == "vic"]

    elif "Applicable To" in list(holidays.columns):
        # convert date column to datetime
        holidays["Date"] = pd.to_datetime(holidays["Date"])

        # take victorian holiday
        holidays = holidays[["vic" in states for states in holidays["Applicable To"]]]

    # delete holidays on weekends
    holidays = holidays[~holidays["Date"].dt.day_name().isin(["Saturday", "Sunday"])]
    # drop duplicated holiday days (wtf)
    holidays = holidays.drop_duplicates(subset="Date")

    holidays["holiday"] = 1

    SOSS_df = df.join(
        holidays.set_index("Date")["holiday"], on="Service_Date"
    ).reset_index()

    # assert that the join did not create rows which `df' didn't already have
    assert len(SOSS_df) == len(df)

    SOSS_df["holiday"] = np.where(pd.isna(SOSS_df["holiday"]), 0, SOSS_df["holiday"])

    # remove 'weekday' classification from any holidays assigned above
    SOSS_df["weekday"] = np.where(SOSS_df["holiday"] == 1, 0, SOSS_df["weekday"])

    # assert that day classifications are mutually exclusive
    assert all([s == 1 for s in (SOSS_df.weekend + SOSS_df.weekday + SOSS_df.holiday)])

    # collapse from 3 cols to one
    if collapse_col:
        SOSS_df["day_type"] = np.where(SOSS_df.weekend == 1, "weekend", pd.NA)
        SOSS_df["day_type"] = np.where(
            SOSS_df.weekday == 1, "weekday", SOSS_df.day_type
        )
        SOSS_df["day_type"] = np.where(
            SOSS_df.holiday == 1, "holiday", SOSS_df.day_type
        )
        SOSS_df = SOSS_df.drop(columns=["weekend", "weekday", "holiday"])

    return SOSS_df
