import logging
from pathlib import Path

import pandas as pd

from utils.service_tools import normalise_timeband_col

logger = logging.getLogger(__name__)


direction_remap = {
    "Down": "D",
    "Up": "U",
    "D": "D",
    "U": "U",
}


def read_service_observation(f, all_cols) -> pd.DataFrame:
    col_list = [
        "Service_Date",
        "Service_Id",
        "Route_Id",
        "Monitoring_Point_Id",
        "TT_Arrival_Time",
        "TT_Departure_Time",
        "DT_Arrival_Time",
        "DT_Departure_Time",
        "AT_Arrival_Time",
        "AT_Departure_Time",
        "EOPR_Punctuality_Point",
    ]

    ROPP_col_remap = {
        "Actual_Arrival_DateTime": "AT_Arrival_Time",
        "Actual_Departure_DateTime": "AT_Departure_Time",
        "Daily_Arrival_DateTime": "DT_Arrival_Time",
        "Daily_Departure_DateTime": "DT_Departure_Time",
        "Is_EOPR_Punctuality_Point": "EOPR_Punctuality_Point",
        "Master_Arrival_DateTime": "TT_Arrival_Time",
        "Master_Departure_DateTime": "TT_Departure_Time",
        "Operating_Day": "Service_Date",
        "Operator_Point_Code": "Monitoring_Point_Id",
        "Opr_Route_Code": "Route_Id",
        "Service_Number": "Service_Id",
    }

    df = pd.read_csv(f, low_memory=False)

    ROPP_colnames_in_df = [col in df.columns for col in ROPP_col_remap.keys()]

    if any(ROPP_colnames_in_df):
        pass

    if all_cols:
        try:
            df = pd.read_csv(f, low_memory=False)
        except:
            df = pd.read_csv(f, low_memory=False)
            df = df.rename(columns=ROPP_col_remap)
    else:
        try:
            df = pd.read_csv(f, usecols=col_list, low_memory=False)
        except:
            df = pd.read_csv(f, low_memory=False)
            df = df.rename(columns=ROPP_col_remap)
            df = df[col_list]

    return df


def convert_SO_cols_to_datetime(df) -> pd.DataFrame:
    # transforming date to datetime
    df["Service_Date"] = pd.to_datetime(df["Service_Date"])

    cols_to_dt = [
        "TT_Arrival_Time",
        "DT_Arrival_Time",
        "AT_Arrival_Time",
        "TT_Departure_Time",
        "DT_Departure_Time",
        "AT_Departure_Time",
    ]
    
    # for col in cols_to_dt:
    #     df[col] = pd.to_datetime(df[col], format='ISO8601', utc=True)

    for col in cols_to_dt:
        df[col] = pd.to_datetime(df[col])

    return df


def load_service_observations(
    data_dir: Path,
    all_cols=False,
    load_existing_parquet: bool = False,
    parquet_name: str = 'service_observations.parquet',
) -> pd.DataFrame:
    parquet_path = data_dir / parquet_name
    parquet_exists = parquet_path.exists()

    if parquet_exists:
        logger.info(
            f"A service observations parquet file exists in the data directory: {str(data_dir.relative_to('.'))}"
        )
    else:
        logger.warning(
            "No service observations parquet file exists in this data directory. Will read CSVs, which is slower."
        )
        logger.info(
            f"Parquet files in {data_dir.name}: {list(data_dir.glob('*.parquet'))}"
        )

    if load_existing_parquet and parquet_exists:
        SO_df = pd.read_parquet(parquet_path)
        return SO_df
    else:
        data_dir = Path(data_dir)
        entries = data_dir.glob("Service_Observation*.csv", case_sensitive=False)
        logger.info(f'Entries: {entries}')
        df_list = (read_service_observation(f, all_cols) for f in entries)

        # convert appropriate columns to datetime objects
        df_list = [convert_SO_cols_to_datetime(df) for df in df_list]

        # Concatenate all DataFrames
        SO_df = pd.concat(df_list, ignore_index=True)

        del df_list

        SO_df = SO_df.rename(
            columns={"EOPR_Punctuality_Point": "OPR_Punctuality_Point"}
        )
        
        return SO_df


def read_service_summary(file, all_cols: bool) -> pd.DataFrame:
    col_list = [
        "Service_Date",
        "Service_Id",
        "EOPR_Timeband",
        "DT_Distance",
        "EOPR_reliability_obs_successful",
        "EOPR_reliability_obs",
        "EOPR_punctuality_obs_successful",
        "EOPR_punctuality_obs",
        "DT_Arrival_Time",
        "AT_Arrival_Time",
        "TT_Arrival_Time",
        "DT_Departure_Time",
        "AT_Departure_Time",
        "TT_Departure_Time",
        "Service_Direction",
        "Reporting_Group",
        "Parent_Route",
        "EOPR_credits",
        "TT_Origin",
        "TT_Destination",
        "DT_Origin",
        "DT_Destination",
        "AT_Origin",
        "AT_Destination",
        "AT_Distance",
        "AT_Loop_Code",
        "AT_Stop_Count",
        "DT_Loop_Code",
        "DT_Stop_Count",
        "EOPR_credits_successful",
        "Route_Id",
        "TT_Loop_Code",
        "TT_Stop_Count",
    ]

    ROPP_col_remap = {
        "Operating_Day": "Service_Date",
        "Service_Number": "Service_Id",
        # "Master_Operational_Time_Band_Code": "EOPR_Timeband",
        "Daily_Total_Distance_In_Metres": "DT_Distance",
        "EOPR_Delivered_Count": "EOPR_reliability_obs_successful",
        "EOPR_Scheduled_Count": "EOPR_reliability_obs",
        "EOPR_OnTime_Count": "EOPR_punctuality_obs_successful",
        "EOPR_Punctuality_Observations_Count": "EOPR_punctuality_obs",
        "Line_Name": "Parent_Route",
        "Daily_Destination_Arrival_DateTime": "DT_Arrival_Time",
        "Actual_Destination_Arrival_DateTime": "AT_Arrival_Time",
        "Master_Destination_Arrival_DateTime": "TT_Arrival_Time",
        "Daily_Origin_Departure_DateTime": "DT_Departure_Time",
        "Actual_Origin_Departure_DateTime": "AT_Departure_Time",
        "Master_Origin_Departure_DateTime": "TT_Departure_Time",
        "Direction_Name": "Service_Direction",
        "Line_Group_Name": "Reporting_Group",
        "Unmitigated_EOPR_Credits_Available_Amount": "EOPR_credits",
        "Master_Origin_Operator_Point_Code": "TT_Origin",
        "Master_Destination_Operator_Point_Code": "TT_Destination",
        "Daily_Origin_Operator_Point_Code": "DT_Origin",
        "Daily_Destination_Operator_Point_Code": "DT_Destination",
        "Actual_Origin_Operator_Point_Code": "AT_Origin",
        "Actual_Destination_Operator_Point_Code": "AT_Destination",
        "Actual_Total_Distance_In_Metres": "AT_Distance",
        "TRN_Actual_Timetable_Loop_Code": "AT_Loop_Code",
        "Actual_Stop_Count": "AT_Stop_Count",
        "TRN_Daily_Timetable_Loop_Code": "DT_Loop_Code",
        "Daily_Stop_Count": "DT_Stop_Count",
        "Unmitigated_EOPR_Credits_Earned_Amount": "EOPR_credits_successful",
        "Opr_Route_Code": "Route_Id",
        "TRN_Master_Timetable_Loop_Code": "TT_Loop_Code",
        "Master_Stop_Count": "TT_Stop_Count",
        'pkw_new': 'pkw_new', # our pkw calculation
    }

    df = pd.read_csv(file, low_memory=False)
    cols = df.columns
    ropp_cols = list(ROPP_col_remap.keys())
    is_ropp_df = any([col in ropp_cols for col in cols])

    if 'pkw_new' in list(cols):
        print('pkw_new in cols')
        col_list.append('pkw_new')

    if is_ropp_df:
        logger.warning('is ropp df')
        df = df.rename(columns=ROPP_col_remap)
        # df["EOPR_Timeband_ROPP"] = df["EOPR_Timeband"]
        df = df[
            list(ROPP_col_remap.values())
            + [
                # "EOPR_Timeband_ROPP",
                "Is_Unplanned_Cancellation",
                "Unplanned_Loop_Bypass_Count",
            ]
        ]
        return df

    else:
        logger.warning('isnt ropp df')
        df = df[col_list]
        return df


def convert_SOSS_cols_to_datetime(SOSS_df) -> pd.DataFrame:
    SOSS_df["Service_Date"] = pd.to_datetime(SOSS_df["Service_Date"])
    SOSS_df["Month"] = SOSS_df["Service_Date"].copy().dt.to_period("M")

    dt_list = [
        "DT_Arrival_Time",
        "AT_Arrival_Time",
        "DT_Departure_Time",
        "AT_Departure_Time",
        "TT_Arrival_Time",
        "TT_Departure_Time",
    ]
    for col in dt_list:
        SOSS_df[col] = pd.to_datetime(SOSS_df[col], format='ISO8601', utc=True)
    return SOSS_df


def convert_SS_cols_to_datetime(df) -> pd.DataFrame:
    # transforming date to datetime
    df["Service_Date"] = pd.to_datetime(df["Service_Date"])
    df["Month"] = df["Service_Date"].copy().dt.to_period("M")

    # transforming time to datetime
    dt_list = [
        "DT_Arrival_Time",
        "AT_Arrival_Time",
        "DT_Departure_Time",
        "AT_Departure_Time",
    ]

    for col in dt_list:
        df[col] = pd.to_datetime(df[col])

    return df

def load_service_summaries(
    data_dir: Path,
    all_cols: bool = False,
    normalise_timeband: bool = True,
    load_existing_parquet: bool = False,
    parquet_name: str = "service_summaries.parquet",
) -> pd.DataFrame:
    parquet_path = data_dir / parquet_name
    parquet_exists = parquet_path.exists()

    if parquet_exists:
        logger.info(
            f"A service summary parquet file exists in the data directory: {str(data_dir.relative_to('.'))}"
        )
    else:
        logger.warning(
            "No service summary parquet file exists in this data directory."
        )
        logger.info(
            f"Parquet files in {data_dir.name}: {list(data_dir.glob('*.parquet'))}"
        )

    if load_existing_parquet and parquet_exists:
        logger.info(f"Loading existing parquet file: {parquet_path.name}")
        SS_df = pd.read_parquet(parquet_path)
        return SS_df

    else:
        logger.info("Not loading existing parquet file.")
        data_dir_path = Path(data_dir)
        entries = list(data_dir_path.glob("Service_Summary*.csv", case_sensitive=False))
        df_list = [read_service_summary(f, all_cols) for f in entries]

        df_list = [convert_SS_cols_to_datetime(df) for df in df_list]

        # Concatenate dataframes
        SS_df = pd.concat(df_list, ignore_index=True)


        SS_df["Service_Direction"] = SS_df["Service_Direction"].map(direction_remap)

        # if normalise_timeband:
        #     SS_df = normalise_timeband_col(SS_df)

        return SS_df
