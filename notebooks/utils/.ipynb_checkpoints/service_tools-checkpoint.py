from typing_extensions import List
from icecream import ic
import numpy as np
import pandas as pd
from pathlib import Path
from datetime import datetime

def create_datetime(r):
    date = r['Service_Date']
    year = date.year
    month = date.month
    day = date.day

    time = r['Service_Time']
    hour = time.hour
    minute = time.minute
    second = time.second
    dt = datetime(year, month, day, hour, minute, second)
    return dt

def determine_cordon_arrival_time(df):
    # each group will have the same 'Service Direction', so taking the first is OK
    direction = list(df.Service_Direction)[0]
    match direction:
        case 'U':
            return df.DT_Arrival_Time.min()
        case 'D':
            return df.DT_Departure_Time.min()

def create_timeband_df(SO_df, SS_df) -> pd.DataFrame:
    MONITORING_POINT_MAP = {
        'JLI':'Jolimont',
        'NRM':'North Melbourne',
        'NME': 'North Melbourne',
        'RMD':'Richmond',
    }

    CORDON_POINTS = list(MONITORING_POINT_MAP.keys())

    SO_df_mp = SO_df[SO_df.Monitoring_Point_Id.isin(CORDON_POINTS)]

    SO_df_joined = SO_df_mp.set_index(['Service_Date', 'Service_Id']) \
                    .join(
                        SS_df.set_index(['Service_Date', 'Service_Id']),
                        rsuffix='_SS'
                    ) \
                    .reset_index()

    SO_cordon_point_times = SO_df_joined.groupby(['Service_Date', 'Service_Id', 'Service_Direction']) \
                                        .apply(determine_cordon_arrival_time)
    SO_cordon_point_times = pd.DataFrame(SO_cordon_point_times).reset_index()
    SO_cordon_point_times['Service_Time'] = SO_cordon_point_times.dt.time
    SO_cordon_point_times = SO_cordon_point_times[['Service_Date', 'Service_Id', 'Service_Time']]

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


def create_degraded_days_df(SO_df, SS_df, lateness_thresholds_secs: List):
    SO_df_copy = SO_df.copy()
    SS_df_copy = SS_df.copy()

    # get Reporting_Group, Parent_Route & Service_Direction from SS_df
    SO_df_copy = SO_df_copy.set_index(['Service_Date', 'Service_Id']) \
                        .join(
                            SS_df_copy.set_index(['Service_Date', 'Service_Id']),
                            rsuffix='_SS',
                        ) \
                        .reset_index()

    # remove duplicate column names
    SO_df_copy = SO_df_copy.loc[:, ~SO_df_copy.columns.duplicated()].copy()
    lateness = SO_df_copy.groupby(['Service_Date', 'Service_Id', 'Service_Direction', 'Parent_Route']).apply(maximum_lateness)

    lateness = pd.DataFrame(lateness).rename(columns={0: 'max_lateness'}).reset_index()

    lateness_dfs = []

    # find services whose max lateness exceeds `lateness_threshold_secs`
    for threshold in lateness_thresholds_secs:
        lateness_over_threshold = lateness[lateness.max_lateness > threshold]

        # get the parent routes on each day who have a service later than `lateness_threshold_secs`
        lateness_over_threshold = lateness_over_threshold.drop_duplicates(subset=['Service_Date', 'Parent_Route'])

        #  mark these parent route's days as degraded
        lateness_over_threshold['max_lateness_threshold_broken'] = threshold
        lateness_over_threshold['degraded'] = 1
        lateness_dfs.append(lateness_over_threshold)

    lateness_ret = pd.concat(lateness_dfs)
    lateness_ret = lateness_ret.sort_values(by='max_lateness_threshold_broken').drop_duplicates(subset=['Service_Date', 'Service_Id', 'max_lateness_threshold_broken'])
    return lateness_ret

def apply_lateness_thresholds(SS_df, SO_df, lateness_thresholds_secs):
    dd = create_degraded_days_df(SO_df, SS_df, lateness_thresholds_secs)

    SS_df = SS_df.set_index(['Service_Date', 'Parent_Route']) \
                    .join(dd.set_index(['Service_Date', 'Parent_Route'])[['degraded', 'max_lateness_threshold_broken']]) \
                    .reset_index()

    SS_df['degraded'] = SS_df['degraded'].fillna(value=0)
    return SS_df
