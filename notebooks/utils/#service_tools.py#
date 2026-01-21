from datetime import datetime, timedelta
from typing import Dict, List, Tuple

import calplot
import numpy as np
import pandas as pd
import yaml
from matplotlib import pyplot as plt
from typing_extensions import List


def create_datetime(r):
    date = r["Service_Date"]
    year = date.year
    month = date.month
    day = date.day

    time = r["Service_Time"]
    hour = time.hour
    minute = time.minute
    second = time.second
    dt = datetime(year, month, day, hour, minute, second)
    return dt


def determine_cordon_arrival_time(df):
    # each group will have the same 'Service Direction', so taking the first is OK
    direction = list(df.Service_Direction)[0]
    match direction:
        case "U":
            return df.DT_Arrival_Time.min()
        case "D":
            return df.DT_Departure_Time.min()


def create_timeband_df(SO_df, SS_df) -> pd.DataFrame:
    MONITORING_POINT_MAP = {
        "JLI": "Jolimont",
        "NRM": "North Melbourne",
        "NME": "North Melbourne",
        "RMD": "Richmond",
    }

    CORDON_POINTS = list(MONITORING_POINT_MAP.keys())

    SO_df_mp = SO_df[SO_df.Monitoring_Point_Id.isin(CORDON_POINTS)]

    SO_df_joined = (
        SO_df_mp.set_index(["Service_Date", "Service_Id"])
        .join(SS_df.set_index(["Service_Date", "Service_Id"]), rsuffix="_SS")
        .reset_index()
    )

    SO_cordon_point_times = SO_df_joined.groupby(
        ["Service_Date", "Service_Id", "Service_Direction"]
    ).apply(determine_cordon_arrival_time)
    SO_cordon_point_times = pd.DataFrame(SO_cordon_point_times).reset_index()
    SO_cordon_point_times["Service_Time"] = SO_cordon_point_times.dt.time
    SO_cordon_point_times = SO_cordon_point_times[
        ["Service_Date", "Service_Id", "Service_Time"]
    ]

    return SO_cordon_point_times


def maximum_lateness(s):
    arrival_lateness = s.AT_Arrival_Time - s.DT_Arrival_Time
    arrival_lateness = [al.total_seconds() for al in arrival_lateness]
    max_arrival_lateness = np.nanmax(arrival_lateness)

    departure_lateness = s.AT_Departure_Time - s.DT_Departure_Time
    departure_lateness = [dl.total_seconds() for dl in departure_lateness]
    max_departure_lateness = np.nanmax(departure_lateness)

    lateness = max(max_arrival_lateness, max_departure_lateness)
    return lateness


def create_degraded_days_df(
    SO_df,
    SS_df,
    lateness_thresholds_secs: List = [],
    ret_df=True,
    drop_dups=True,
):
    req_cols = [
        "Service_Date",
        "Service_Id",
        "Service_Direction",
        "Parent_Route",
        "Planned_Arrival_Time",
        "Planned_Departure_Time",
        "Actual_Arrival_Time",
        "Actual_Departure_Time",
    ]

    ss_remapped = any([col not in list(SS_df.columns) for col in req_cols])
    so_remapped = any([col not in list(SO_df.columns) for col in req_cols])
    if ss_remapped | so_remapped:
        col_map = {
            "Date": "Service_Date",
            "TDN": "Service_Id",
            "Direction": "Service_Direction",
            "Line": "Parent_Route",
            "Planned_Arrival_Time": "DT_Arrival_Time",
            "Planned_Departure_Time": "DT_Departure_Time",
            "Actual_Arrival_Time": "AT_Arrival_Time",
            "Actual_Departure_Time": "AT_Departure_Time",
        }

        SO_df_copy = SO_df.rename(columns=col_map).copy()
        SS_df_copy = SS_df.rename(columns=col_map).copy()

    else:
        SO_df_copy = SO_df.copy()
        SS_df_copy = SS_df.copy()

    # get Reporting_Group, Parent_Route & Service_Direction from SS_df
    SO_df_copy = (
        SO_df_copy.set_index(["Service_Date", "Service_Id"])
        .join(
            SS_df_copy.set_index(["Service_Date", "Service_Id"]),
            rsuffix="_SS",
        )
        .reset_index()
    )

    # remove duplicate column names
    SO_df_copy = SO_df_copy.loc[:, ~SO_df_copy.columns.duplicated()].copy()

    lateness = SO_df_copy.groupby(
        ["Service_Date", "Service_Id", "Service_Direction", "Parent_Route"]
    ).apply(maximum_lateness)

    lateness = pd.DataFrame(lateness).rename(columns={0: "max_lateness"}).reset_index()

    lateness_dfs = []
    lateness_dicts = {}

    # find services whose max lateness exceeds `lateness_threshold_secs`
    for threshold in lateness_thresholds_secs:
        lateness_over_threshold = lateness[lateness.max_lateness > threshold]

        if drop_dups:
            # get the parent routes on each day who have a service later than `lateness_threshold_secs`
            lateness_over_threshold = lateness_over_threshold.drop_duplicates(
                subset=["Service_Date", "Parent_Route"]
            )

        #  mark these parent route's days as degraded
        lateness_over_threshold["max_lateness_threshold_broken"] = threshold
        lateness_over_threshold["degraded"] = 1

        if ret_df:
            lateness_dfs.append(lateness_over_threshold)
        else:
            lateness_dicts[threshold] = lateness_over_threshold

    if ret_df:
        lateness_ret = pd.concat(lateness_dfs)
        return lateness_ret

    else:
        return lateness_dicts


def apply_lateness_thresholds(SS_df, SO_df, lateness_thresholds_secs):
    dd = create_degraded_days_df(SO_df, SS_df, lateness_thresholds_secs)

    SS_df = (
        SS_df.set_index(["Service_Date", "Parent_Route"])
        .join(
            dd.set_index(["Service_Date", "Parent_Route"])[
                ["degraded", "max_lateness_threshold_broken"]
            ]
        )
        .reset_index()
    )

    SS_df["degraded"] = SS_df["degraded"].fillna(value=0)
    return SS_df


def week_to_datetime(year: int, week_number: int, day_of_week: int = 1) -> datetime:
    """
    Convert a year and week number to a datetime object.

    Args:
        year: Four-digit year
        week_number: Week number (1-53)
        day_of_week: Day of week (1=Monday, 7=Sunday)

    Returns:
        datetime object representing the specified date
    """
    # Get first day of the year
    first_day = datetime(year, 1, 1)

    # Adjust to Monday if necessary
    if first_day.weekday() > 3:
        first_day += timedelta(days=7 - first_day.weekday())
    else:
        first_day -= timedelta(days=first_day.weekday())

    # Add weeks
    return first_day + timedelta(weeks=week_number - 1, days=day_of_week - 1)


# TODO fix this so that 2024 is not implicit
class TrainLineExclusionReader:
    def __init__(self, yaml_path: str):
        self.exclusions: Dict[str, List[Tuple[int, int]]] = {}
        self._load_yaml(yaml_path)

    def _load_yaml(self, yaml_path: str) -> None:
        """Load exclusion specifications from YAML file."""
        with open(yaml_path, "r") as f:
            data = yaml.safe_load(f)

        for year, line_data in data.items():
            # Convert week ranges to numerical format
            year = int(year)
            for line_name, periods in line_data.items():
                numeric_periods = []
                for period in periods:
                    start_week = self._parse_week(period["start"])
                    end_week = self._parse_week(period["end"]) + 1
                    start_date = week_to_datetime(year, start_week)
                    end_date = week_to_datetime(year, end_week)
                    numeric_periods.append((start_date, end_date))

                if line_name in list(self.exclusions.keys()):
                    # list already exists with exclusion dates, append to it
                    updated_list = self.exclusions[line_name] + numeric_periods
                    self.exclusions[line_name] = updated_list
                else:
                    # create new list for the line
                    self.exclusions[line_name] = numeric_periods

    @staticmethod
    def _parse_week(week_str: str) -> int:
        """Convert week string (e.g., 'W23') to numerical week number."""
        return int(week_str.replace("W", ""))


def normalise_timeband_col(SS_df):
    SS_df_ROPP = SS_df[~SS_df.EOPR_Timeband_ROPP.isnull()].copy()
    SS_df_oldstyle = SS_df[SS_df.EOPR_Timeband_ROPP.isnull()].copy()

    ## remap POP and INP entries to be DAY
    ROPP_timeband_remap = {
        "POP": "DAY",
        "INP": "DAY",
    }
    SS_df_ROPP["EOPR_Timeband"] = SS_df_ROPP.EOPR_Timeband_ROPP.map(
        lambda x: ROPP_timeband_remap.get(x, x)
    )

    # Set 'EOPR_Timeband value to 'CAN' when Cancel == 1
    SS_df_ROPP.loc[SS_df_ROPP["Is_Unplanned_Cancellation"] == 1.0, "EOPR_Timeband"] = (
        "CAN"
    )

    # drop 'EOPR_Timeband_ROPP' from both dataframes
    SS_df_ROPP = SS_df_ROPP.reset_index().drop(columns=["EOPR_Timeband_ROPP"])
    SS_df_oldstyle = SS_df_oldstyle.drop(columns=["EOPR_Timeband_ROPP"])

    # recombine to SS_df
    SS_df = pd.concat([SS_df_oldstyle, SS_df_ROPP])

    return SS_df


def calendar_heatplot(df, datecol):
    daily_counts = (
        df[datecol]
        .dt.floor("d")
        .value_counts()
        .rename_axis("date")
        .reset_index(name="count")
    )
    daily_counts = daily_counts.set_index("date")

    calplot.calplot(daily_counts["count"], suptitle_kws={"x": 0.5, "y": 1.0})
    plt.show()


def filter_exclusions(SOSS_df, reader):
    SOSS_df["to_filter"] = False

    for line, exclusions in reader.exclusions.items():
        if line == "all":
            for exclusion in exclusions:
                start = exclusion[0]
                end = exclusion[1]
                SOSS_df["to_filter"] = np.where(
                    (SOSS_df["Date"] >= start) & (SOSS_df["Date"] < end),
                    True,
                    SOSS_df["to_filter"],
                )
        else:
            for exclusion in exclusions:
                start = exclusion[0]
                end = exclusion[1]
                SOSS_df["to_filter"] = np.where(
                    (SOSS_df["Line"] == line)
                    & (SOSS_df["Date"] >= start)
                    & (SOSS_df["Date"] < end),
                    True,
                    SOSS_df["to_filter"],
                )
    return SOSS_df[~SOSS_df.to_filter].drop(columns=["to_filter"])


def keep_entries_between(
    df: pd.DataFrame, date_col: str, start_date: str, end_date: str
) -> pd.DataFrame:
    df = df[df[date_col] >= start_date]
    df = df[df[date_col] <= end_date]
    return df
