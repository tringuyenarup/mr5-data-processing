from datetime import datetime, timedelta

import pandas as pd


def parse_formed_by_col(formed_by_string):
    fs = formed_by_string.split("\n")
    # 'from_tdn', 'from_time', 'from_direction'
    match len(fs):
        case 3:
            d = {
                "Formed By On Arrival": formed_by_string,
                "from_tdn": fs[0],
                "from_time": fs[1].replace("\xa0", " "),
                "from_direction": fs[2],
            }
            return d
        # case 4:
        #     d = {
        #         'Formed By On Arrival': formed_by_string,
        #         'to_tdn': fs[0],
        #         'to_time': fs[1].replace('\xa0', ' '),
        #         'to_direction': fs[2],
        #         'to_direction_alt': fs[3],
        #     }
        #     return d
        case 6:
            d = {
                "Formed By On Arrival": formed_by_string,
                "from_tdn": fs[0],
                "from_time": fs[1].replace("\xa0", " "),
                "from_direction": fs[2],
                "second_from_tdn": fs[3],
                "second_from_time": fs[4].replace("\xa0", " "),
                "second_from_direction": fs[5],
            }
            return d


def parse_forms_col(forms_string):
    fs = forms_string.split("\n")
    match len(fs):
        case 3:
            d = {
                "Forms": forms_string,
                "to_tdn": fs[0],
                "to_time": fs[1].replace("\xa0", " "),
                "to_direction": fs[2],
            }
            return d
        case 4:
            d = {
                "Forms": forms_string,
                "to_tdn": fs[0],
                "to_time": fs[1].replace("\xa0", " "),
                "to_direction": fs[2],
                "to_direction_alt": fs[3],
            }
            return d
        case 6:
            if "OFF" in forms_string:
                d = {
                    "Forms": forms_string,
                    "to_tdn": fs[0],
                    "to_time": fs[1].replace("\xa0", " "),
                    "to_direction": fs[2],
                }
                return d
            else:
                d = {
                    "Forms": forms_string,
                    "to_tdn": fs[0],
                    "to_time": fs[1].replace("\xa0", " "),
                    "to_direction": fs[2],
                    "second_to_tdn": fs[3],
                    "second_to_time": fs[4].replace("\xa0", " "),
                    "second_to_direction": fs[5],
                }
                return d
        case 7:
            if "OFF" in forms_string:
                d = {
                    "Forms": forms_string,
                    "to_tdn": fs[0],
                    "to_time": fs[1].replace("\xa0", " "),
                    "to_direction": fs[2],
                }
                return d
            else:
                d = {
                    "Forms": forms_string,
                    "to_tdn": fs[0],
                    "to_time": fs[1].replace("\xa0", " "),
                    "to_direction": fs[2],
                    "second_to_tdn": fs[3],
                    "second_to_time": fs[4].replace("\xa0", " "),
                    "second_to_direction": fs[5],
                }
                return d


def determine_turnbacks(tts):
    tdn_dicts = []
    for tdn in tts.tdn.unique():
        stops = tts[tts.tdn == tdn]
        first_stop = stops.iloc[0]
        second_stop = stops.iloc[1]
        second_last_stop = stops.iloc[-2]
        last_stop = stops.iloc[-1]
        direction = first_stop["xl_sh_name"]
        train_type = first_stop["Train Type"]

        formed_by_tdn = first_stop.from_tdn
        formed_by_stops = tts[tts.tdn == formed_by_tdn]
        if len(formed_by_stops) != 0:
            formed_by_first_stop = formed_by_stops.iloc[0]
            formed_by_second_stop = formed_by_stops.iloc[1]
            formed_by_second_last_stop = formed_by_stops.iloc[-2]
            formed_by_last_stop = formed_by_stops.iloc[-1]
            formed_by_direction = formed_by_first_stop["xl_sh_name"]
            formed_by_traintype = formed_by_first_stop["Train Type"]

            both_elec = train_type == formed_by_traintype == "Elec."
            station_before_termination = formed_by_second_last_stop.station
            station_after_formation = second_stop.station

            if station_after_formation == station_before_termination:
                tdn_dicts.append(
                    {
                        "tdn": tdn,
                        "type": "turnback",
                        "both_elec": both_elec,
                        "station_names": f"before termination: {station_before_termination}, after termination: {station_after_formation}",
                    }
                )
            else:
                tdn_dicts.append(
                    {
                        "tdn": tdn,
                        "type": "through",
                        "both_elec": both_elec,
                        "station_names": f"before termination: {station_before_termination}, after termination: {station_after_formation}",
                    }
                )
        else:
            tdn_dicts.append({"tdn": tdn, "type": "new"})

    tbs = pd.DataFrame(tdn_dicts)
    tts = tts.join(tbs.set_index("tdn"), on="tdn")
    tts = tts[tts.both_elec == True]
    return tts


def retake_start_stop_entries(df):
    mins = (
        df.groupby("tdn")
        .apply(lambda x: x.nsmallest(1, "arrival_time"))
        .reset_index(drop=True)
    )
    maxs = (
        df.groupby("tdn")
        .apply(lambda x: x.nlargest(1, "arrival_time"))
        .reset_index(drop=True)
    )
    conn = pd.concat([mins, maxs])
    return conn


def process_connections(xl_folder):
    xl_sheets = [p for p in xl_folder.glob("*.xlsx") if "~" not in p.name]
    dfs = [read_timetable_excel(p) for p in xl_sheets]
    df = pd.concat(dfs)
    df = determine_turnbacks(df)
    df = retake_start_stop_entries(df)
    df = process_tdn_grouping(df)
    return df


def read_timetable_excel(xl_path):
    xl_filename = xl_path.name
    conn_dfs = pd.read_excel(xl_path, sheet_name=None, engine="openpyxl")

    df_list = []
    for direction, df in conn_dfs.items():
        processed_tt = process_raw_xlsheets(df, direction, xl_filename)
        df_list.append(processed_tt)

    df = pd.concat(df_list)
    return df


def get_min_transition_time(r):
    station_min_times = {
        "cranbourne": 300,
        "upfield": 180,
        "werribee": 180,
        "pakenham east": 300,
        "sunbury": 180,
    }

    station = r.station.lower()

    if "flinders" in station:
        fss_platform = r["FSS Platform No."].split(" ")[-1]

        if fss_platform == 5:
            return 20

        if r.type == "turnback":
            if fss_platform == 13:
                return 90
            else:
                return 120
        elif r.type == "through":
            return 60
    else:
        return station_min_times.get(station, 120)


def process_tdn_grouping(conn):
    g = conn.groupby("tdn")
    ret_rows = []
    for tdn, tdn_df in g:
        # assert len(tdn_df) == 2

        start = tdn_df.iloc[0]
        finish = tdn_df.iloc[1]

        start_arrival_time = start.arrival_time
        start_from_time = start.from_time
        if start_from_time > start_arrival_time:
            start_arrival_time = start_arrival_time + timedelta(1)

        finish_arrival_time = finish.to_time
        finish_from_time = finish.arrival_time
        if finish_from_time > finish_arrival_time:
            finish_arrival_time = finish_arrival_time + timedelta(1)

        init_row = {
            "WaitTrainName": tdn,
            "Arr.Station": start.station,
            "Arr.TrName": start.from_tdn,
            "availabletransitiontime": (
                start_arrival_time - start_from_time
            ).total_seconds(),
            "Min.transitiontime": get_min_transition_time(start),
            "Arr.trainclass": start["Train Type"],
            # 'movement_type': start.type,
            # 'stations': start.station_names,
        }

        # second_row = {
        #     'WaitTrainName': start.to_tdn,
        #     'Arr.Station': finish.station,
        #     'Arr.TrName': start.tdn,
        #     'availabletransitiontime': (finish_arrival_time - finish_from_time).total_seconds(),
        #     'Min.transitiontime': get_min_transition_time(finish),
        #     'Arr.trainclass': start['Train Type'],
        #     'movement_type': finish.type,
        #     'stations': finish.station_names
        # }

        # if not pd.isna(start.second_to_tdn):
        #     second_finish_arrival_time = finish.second_to_time
        #     if (finish_from_time > second_finish_arrival_time):
        #         second_finish_arrival_time = finish_arrival_time + timedelta(1)

        #     split_row = {
        #         'WaitTrainName': start.second_to_tdn,
        #         'Arr.Station': finish.station,
        #         'Arr.TrName': start.tdn,
        #         'availabletransitiontime': (second_finish_arrival_time - finish_from_time).total_seconds(),
        #         'Arr.trainclass': start['Train Type'],
        #     }
        #     ret_rows.append(split_row)

        ret_rows.append(init_row)
        # ret_rows.append(second_row)

    ret_df = pd.DataFrame(ret_rows)
    return ret_df


def process_raw_xlsheets(df, direction, filename):
    # transpose and reset index
    conn = df.T.reset_index()

    # set columns to values in first row
    conn.columns = list(conn.iloc[0])

    # drop first row
    conn = conn[1:]

    # drop useless columns and unpivot
    drop_cols = ["Orig. Loc. Code", "Dest. Loc. Code", "Days Run Exception"]
    melt_cols = ["Formed By On Arrival", "Business ID", "Forms", "Train Type"]

    for c in list(conn.columns):
        if pd.isna(c):
            pass
        elif "fss platform" in c.lower():
            melt_cols.append(c)
        elif "platform" in c.lower():
            drop_cols.append(c)

    conn = conn.drop(columns=drop_cols).melt(id_vars=melt_cols)

    # rename Business ID to tdn
    conn = conn.rename(columns={"Business ID": "tdn"})

    # drop rows with nan values
    conn = conn.dropna(how="all")
    conn = conn.dropna(subset=["variable", "value", "Formed By On Arrival", "Forms"])

    # drop 'ON' & 'OFF' values in the 'Formed By On Arrival' & 'Forms' columns
    # conn = conn[~conn['Formed By On Arrival'].isin(['ON'])]
    conn = conn[~conn["Forms"].isin(["OFF"])]

    # filter vlocity train type
    conn = conn[~conn["Train Type"].str.contains("VLocity")]

    # split 'Formed By On Arrival' into new & separate dataframe then join back
    parsed_formed_by_col = list(conn["Formed By On Arrival"].map(parse_formed_by_col))
    parsed_formed_by_col = [v for v in parsed_formed_by_col if v != None]

    formed_by_df = pd.DataFrame(parsed_formed_by_col).drop_duplicates()
    conn = conn.join(
        formed_by_df.set_index("Formed By On Arrival"), on="Formed By On Arrival"
    )

    # split 'Forms' into new & separate dataframe then join back
    forms_df = pd.DataFrame(list(conn.Forms.map(parse_forms_col))).drop_duplicates()
    conn = conn.join(forms_df.set_index("Forms"), on="Forms")

    # drop un-needed columns
    conn = conn.drop(columns=["Formed By On Arrival", "Forms"])

    # drop 'Train Type' observations
    conn = conn[~conn.variable.isin(["Train Type"])]

    # drop '....' values which arent stop-times
    conn = conn[["." not in v for v in conn.value]]

    # drop 'D', 'S' or 'N' values
    conn = conn[[v not in ["D", "S", "N"] for v in conn.value]]

    # parse times
    time_cols = ["value", "from_time", "to_time", "second_to_time"]

    def process_time(t):
        t = t.replace("\xa0", " ")
        t = t.strip("D")
        if t == "24 00":
            ts = datetime.strptime("00 00", "%H %M") + timedelta(1)
            return ts
        elif "~" in t:
            return t
        elif "PL" in t:
            return t
        elif "D" in t:
            return t
        else:
            ts = datetime.strptime(t, "%H %M")
            return ts

    for c in time_cols:
        tc = [v.strip("*") if not pd.isna(v) else v for v in conn[c]]
        tc = [process_time(t) if not pd.isna(t) else t for t in tc]
        conn[c] = tc

    # rename columns
    conn = conn.rename(
        columns={
            "variable": "station",
            "value": "arrival_time",
        }
    )

    # drop junction stations
    conn = conn[~conn.station.str.contains("Junction")]

    # # sort by arrival time
    # conn = conn.sort_values(['tdn', 'arrival_time'], ascending=False) \
    #                             .drop_duplicates(['tdn'])

    conn = conn.infer_objects()
    mins = (
        conn.groupby("tdn")
        .apply(lambda x: x.nsmallest(2, "arrival_time"))
        .reset_index(drop=True)
    )
    maxs = (
        conn.groupby("tdn")
        .apply(lambda x: x.nlargest(2, "arrival_time"))
        .reset_index(drop=True)
        .sort_values(by="arrival_time")
    )

    # conn = conn.loc[all_indices].sort_values(['tdn', 'arrival_time']
    conn = pd.concat([mins, maxs])
    # conn = process_tdn_grouping(conn)

    conn["xl_sh_name"] = direction
    conn["xl_filename"] = filename
    return conn
