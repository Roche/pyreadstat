#-*- coding: utf-8 -*-
# #############################################################################
# Copyright 2018 Hoffmann-La Roche
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#   http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
# #############################################################################

from datetime import datetime, timedelta, date
from concurrent.futures import ThreadPoolExecutor
import unittest
from unittest.mock import patch
import os
import sys
import shutil
import multiprocessing as mp
import tempfile
import warnings
import time
import zipfile
import io

import pandas as pd
import narwhals as nw
import numpy as np
import polars as pl

is_pathlib_available = False
try:
    from pathlib import Path
    is_pathlib_available = True
except:
    pass

is_pandas_version_newer_than_2 = int(pd.__version__.split(".")[0])>2
is_polars_version_newer_than_1 = int(pl.__version__.split(".")[0])>1

class TestBasic(unittest.TestCase):
    """
    Test suite for pyreadstat.
    """

    def _prepare_data(self):
        
        #backend = 'polars'
        global backend
        self.backend = backend

        self.script_folder = os.path.dirname(os.path.realpath(__file__))
        self.parent_folder = os.path.split(self.script_folder)[0]
        self.data_folder = os.path.join(self.parent_folder, "test_data")
        self.basic_data_folder = os.path.join(self.data_folder, "basic")
        self.catalog_data_folder = os.path.join(self.data_folder, "sas_catalog")
        self.international_data_folder = os.path.join(self.data_folder, "ínternátionál")
        self.missing_data_folder = os.path.join(self.data_folder, "missing_data")
        self.mr_data_folder = os.path.join(self.data_folder, "multiple_response")
        self.write_folder = os.path.join(self.data_folder, "write")
        if not os.path.isdir(self.write_folder):
            os.makedirs(self.write_folder)


        # basic
        pandas_csv = os.path.join(self.basic_data_folder, "sample.csv")
        #df_pandas = pl.read_csv(pandas_csv, try_parse_dates=True)
        kwds = {}
        if backend == "polars":
            kwds["try_parse_dates"] = True
        df_pandas = nw.read_csv(pandas_csv, backend=backend, **kwds)
        if backend == "pandas":
            df_pandas = df_pandas.to_native()
            df_pandas["mydate"] = [datetime.strptime(x, '%Y-%m-%d').date() if type(x) == str else float('nan') for x in df_pandas["mydate"]]
            df_pandas["dtime"] = [datetime.strptime(x, '%Y-%m-%dT%H:%M:%S.000000') if type(x) == str else float('nan') for x in df_pandas["dtime"]]
            df_pandas["mytime"] = [datetime.strptime(x, '%H:%M:%S.000000').time() if type(x) == str else float('nan') for x in df_pandas["mytime"]]
            df_pandas = nw.from_native(df_pandas)
        df_pandas = df_pandas.with_columns(nw.col("myord", "mylabl").cast(nw.Float64))
        self.df_pandas = df_pandas.to_native()
        # skip some columns
        self.usecols = ['mynum', 'myord']
        cols_to_drop = list(set(df_pandas.columns) - set(self.usecols))
        self.df_usecols = df_pandas.drop(cols_to_drop).to_native()#, axis=1)

        # no dates
        nodates_spss_csv = os.path.join(self.basic_data_folder, "sample_nodate_spss.csv")
        df_nodates_spss = nw.read_csv(nodates_spss_csv, backend=backend)
        df_nodates_spss = df_nodates_spss.with_columns(nw.col("myord", "mylabl").cast(nw.Float64))
        self.df_nodates_spss = df_nodates_spss.to_native()

        nodates_sastata_csv = os.path.join(self.basic_data_folder, "sample_nodate_sas_stata.csv")
        df_nodates_sastata = nw.read_csv(nodates_sastata_csv, backend=backend)
        df_nodates_sastata = df_nodates_sastata.with_columns(nw.col("myord", "mylabl").cast(nw.Float64))
        self.df_nodates_sastata = df_nodates_sastata.to_native()

        # xport files v5 vs v8
        self.xptv5v8 = nw.from_dict({'i': [float(x) for x in range(1,11)]}, backend=backend).to_native()
        # formatted
        mylabl_format = {1.0:"Male", 2.0:"Female"}
        myord_format = {1.0:"low", 2.0:"medium", 3.0:"high"}
        df_pandas_formatted = df_pandas.clone()
        df_pandas_formatted = df_pandas_formatted.with_columns(nw.col("mylabl").replace_strict(mylabl_format))
        df_pandas_formatted = df_pandas_formatted.with_columns(nw.col("myord").replace_strict(myord_format))
        df_pandas_formatted = df_pandas_formatted.with_columns(nw.col("myord", "mylabl").cast(nw.Categorical))
        self.df_pandas_formatted = df_pandas_formatted.to_native()
        # sas formatted
        sas_formatted = os.path.join(self.catalog_data_folder, "sas_formatted.csv")
        df_sas = nw.read_csv(sas_formatted, backend=backend)
        df_sas = df_sas.with_columns(nw.col("SEXA", "SEXB").cast(nw.Categorical))
        self.df_sas_format = df_sas.to_native()

        # missing data
        pandas_missing_sav_csv = os.path.join(self.basic_data_folder, "sample_missing.csv")
        kwds = {}
        if backend == "pandas":
            kwds["na_values"] = "#NULL!"
            kwds["keep_default_na"] = False
        if backend == "polars":
            kwds["null_values"] = "#NULL!"
            kwds["try_parse_dates"] = True
            if is_polars_version_newer_than_1:
                kwds["empty_string_is_null"] = False
            else:
                kwds["missing_utf8_is_empty_string"] = True
        df_missing_sav = nw.read_csv(pandas_missing_sav_csv, backend=backend, **kwds )
        df_missing_sav = df_missing_sav.to_native()
        if backend == "pandas":
            df_missing_sav["mydate"] = [datetime.strptime(x, '%Y-%m-%d').date() if type(x) == str else float('nan') for x in
                                    df_missing_sav["mydate"]]
            df_missing_sav["dtime"] = [datetime.strptime(x, '%Y-%m-%dT%H:%M:%S.000000') if type(x) == str else float('nan') for x
                              in df_missing_sav["dtime"]]
            df_missing_sav["mytime"] = [datetime.strptime(x, '%H:%M:%S.000000').time() if type(x) == str else float('nan') for x
                               in df_missing_sav["mytime"]]
        self.df_missing_sav = df_missing_sav
        # user missing
        pandas_missing_user_sav_csv = os.path.join(self.basic_data_folder, "sample_missing_user.csv")
        df_user_missing_sav = nw.read_csv(pandas_missing_user_sav_csv, backend=backend, **kwds)
        df_user_missing_sav = df_user_missing_sav.to_native()
        if backend == "pandas":
            df_user_missing_sav["mydate"] = [datetime.strptime(x, '%Y-%m-%d').date() if type(x) == str else float('nan') for x in
                                             df_user_missing_sav["mydate"]]
            df_user_missing_sav["dtime"] = [datetime.strptime(x, '%Y-%m-%dT%H:%M:%S.000000') if type(x) == str else float('nan')
                                       for x in df_user_missing_sav["dtime"]]
            df_user_missing_sav["mytime"] = [datetime.strptime(x, '%H:%M:%S.000000').time() if type(x) == str else float('nan')
                                        for x in df_user_missing_sav["mytime"]]
        self.df_user_missing_sav = df_user_missing_sav

        # dates
        sas_dates = os.path.join(self.basic_data_folder, "dates.csv")
        kwds = {}
        if backend == "polars":
            kwds["try_parse_dates"] = True
        df_dates_raw = nw.read_csv(sas_dates,backend=backend, **kwds)
        df_dates1 = df_dates_raw.clone()
        if backend == "pandas":
            df_dates1 = df_dates1.to_native()
            df_dates1["date"] = pd.to_datetime(df_dates1["date"])
            df_dates1["dtime"] = pd.to_datetime(df_dates1["dtime"])
            df_dates1["time"] = pd.to_datetime(df_dates1["time"], format='%H:%M:%S')
            df_dates1["time"] = df_dates1["time"].apply(lambda x: x.time())
        else:
            df_dates1 = df_dates1.with_columns(nw.col("date").cast(nw.Date)).to_native()

        self.df_sas_dates_as_pandas = df_dates1

        if backend == "pandas":
            df_dates2 = df_dates1.copy()
            df_dates2["date"] = df_dates2["date"].apply(lambda x: x.date())
            self.df_sas_dates = df_dates2
            self.df_sas_dates2 = pd.concat([self.df_sas_dates, pd.DataFrame([[np.nan, pd.NaT, np.nan]],columns=["date", "dtime", "time"])], ignore_index=True)
        else:
            df_dates2 = df_dates_raw.clone()#.with_columns(nw.col("time").cast(nw.Time))
            self.df_sas_dates = df_dates2.to_native()
            #schema = {"date": nw.Date, "dtime": nw.Datetime("ns"), "time": nw.Time()}
            self.df_sas_dates2 = nw.concat([df_dates2, nw.from_dict({"date":[None], "dtime":[None], "time":[None]}, backend=backend)]).to_native() #, schema=schema

        # datetime and time variables with fractional seconds as well as unusual date, time and datetime formats
        sas_fractional_seconds = os.path.join(self.basic_data_folder, "fractional_seconds.csv")
        if backend == "polars":
            kwds["try_parse_dates"] = True
        df_fractional_seconds_raw = nw.read_csv(sas_fractional_seconds,backend=backend, **kwds)
        df_fractional_seconds1 = df_fractional_seconds_raw.clone()
        df_fractional_seconds1 = df_fractional_seconds1.to_native()
        if backend == "pandas":
            if is_pandas_version_newer_than_2:
                df_fractional_seconds1["date"] = pd.to_datetime(df_fractional_seconds1["date"])
                df_fractional_seconds1["dtime"] = pd.to_datetime(df_fractional_seconds1["dtime"])
            else:
                df_fractional_seconds1["date"] = pd.Series(np.array(df_fractional_seconds1["date"], dtype="datetime64[D]"))
                df_fractional_seconds1["dtime"] = pd.Series(np.array(df_fractional_seconds1["dtime"], dtype="datetime64[us]"))
                df_fractional_seconds1["dtime"] = df_fractional_seconds1["dtime"].dt.to_pydatetime()
            df_fractional_seconds1["date"] = df_fractional_seconds1["date"].apply(lambda x: x.date())
            df_fractional_seconds1["time"] = pd.to_datetime(df_fractional_seconds1["time"], format='%H:%M:%S.%f')
            df_fractional_seconds1["time"] = df_fractional_seconds1["time"].apply(lambda x: x.time())
        self.df_sas_fractional_seconds = df_fractional_seconds1

        # character column with nan and object column with nan (object pyreadstat writer doesn't know what to do with)
        if backend == "pandas":
            self.df_charnan = pd.DataFrame([[0,np.nan,np.nan],[1,"test", timedelta]], columns = ["integer", "string", "object"])
        else:
            self.df_charnan = nw.from_dict({'integer': [0, 1], "string": [None, "test"], "object": [None, timedelta]}, backend=backend).to_native()

        # long string

        self.df_longstr = nw.from_dict({
                "v1": [
                     """Lorem ipsum dolor sit amet, consectetur adipiscing elit. Maecenas ac pretium sem. Fusce aliquet
                    augue rhoncus consequat pulvinar. In est ex, porta congue diam sed, laoreet suscipit purus. Phasellus mollis
                    lobortis tellus at vehicula. Etiam egestas augue id massa bibendum volutpat id et ipsum. Praesent ut lorem
                    rhoncus, pharetra risus sed, pharetra sem. In pulvinar egestas erat, id condimentum tortor tempus sed. Duis
                    ornare lacus ut ligula congue, non convallis urna dignissim. Etiam vehicula turpis sit amet nisi finibus
                    laoreet. Duis molestie consequat nulla, non lobortis est tempus sit amet. Quisque elit est,
                    congue non commodo vitae, porttitor ac erat. """ *3,
                     "fgsdghshsgh",
                     "gsfdgsdg",
                ],
                "v2": [
                     "gsfdgsfdgsfg",
                     "fgsdghshsgh",
                     "gsfdgsdg",
                ],

            }, backend=backend).to_native()

    def setUp(self):

        # set paths
        self._prepare_data()

    def test_sas7bdat(self):
        df, meta = pyreadstat.read_sas7bdat(os.path.join(self.basic_data_folder, "sample.sas7bdat"), output_format=self.backend)
        self.assertTrue(df.equals(self.df_pandas))
        self.assertTrue(meta.number_columns == len(self.df_pandas.columns))
        self.assertTrue(meta.number_rows == len(self.df_pandas))
        #self.assertTrue(meta.creation_time==datetime(2018, 8, 16, 18, 21, 52))
        #self.assertTrue(meta.modification_time==datetime(2018, 8, 16, 18, 21, 52))

    def test_sas7bdat_bincompressed(self):
        df, meta = pyreadstat.read_sas7bdat(os.path.join(self.basic_data_folder, "sample_bincompressed.sas7bdat"), output_format=self.backend)
        self.assertTrue(df.equals(self.df_pandas))
        self.assertTrue(meta.number_columns == len(self.df_pandas.columns))
        self.assertTrue(meta.number_rows == len(self.df_pandas))

    def test_sas7bdat_metaonly(self):
        df, meta = pyreadstat.read_sas7bdat(os.path.join(self.basic_data_folder, "sample.sas7bdat"), output_format=self.backend)
        df2, meta2 = pyreadstat.read_sas7bdat(os.path.join(self.basic_data_folder, "sample.sas7bdat"), metadataonly=True, output_format=self.backend)
        self.assertTrue(len(df2)==0)
        self.assertTrue(meta.number_columns == meta2.number_columns)
        self.assertTrue(meta.number_rows == meta2.number_rows)
        self.assertTrue(meta.column_names == meta2.column_names)
        self.assertTrue(meta.column_labels == meta2.column_labels)
        self.assertTrue(meta.readstat_variable_types["mychar"]=="string")
        self.assertTrue(meta.readstat_variable_types["myord"]=="double")
        self.assertTrue(meta.readstat_variable_types["dtime"]=="double")

    def test_sas7bdat_usecols(self):
        df, meta = pyreadstat.read_sas7bdat(os.path.join(self.basic_data_folder, "sample.sas7bdat"), usecols=self.usecols, output_format=self.backend)
        self.assertTrue(df.equals(self.df_usecols))
        self.assertTrue(meta.number_columns == len(self.usecols))
        self.assertTrue(meta.column_names == self.usecols)
        
    def test_sas7bdat_international(self):
        """
        On windows, paths with international characters are problematic. This is verifying that it is working as expected
        """
        # in addition, this works only in python 3
        if sys.version_info[0]>2:
            df, meta = pyreadstat.read_sas7bdat(os.path.join(self.international_data_folder, "sample.sas7bdat"), output_format=self.backend)
            self.assertTrue(df.equals(self.df_pandas))
            self.assertTrue(meta.number_columns == len(self.df_pandas.columns))
            self.assertTrue(meta.number_rows == len(self.df_pandas))

    def test_sas7bdat_nodates(self):
        df, meta = pyreadstat.read_sas7bdat(os.path.join(self.basic_data_folder, "sample.sas7bdat"), disable_datetime_conversion=True, output_format=self.backend)
        self.assertTrue(df.equals(self.df_nodates_sastata))

    def test_sas7bdat_chunk(self):
        df, meta = pyreadstat.read_sas7bdat(os.path.join(self.basic_data_folder, "sample.sas7bdat"), row_limit = 2, row_offset =1, output_format=self.backend)
        df_pandas = nw.from_native(self.df_pandas)[1:3].to_native()
        if self.backend == "pandas":
            df_pandas = df_pandas.reset_index(drop=True)
            df_pandas["dtime"] = pd.to_datetime(df_pandas["dtime"])
        self.assertTrue(df.equals(df_pandas))
        self.assertTrue(meta.number_columns == len(self.df_pandas.columns))
        self.assertTrue(meta.number_rows == len(df_pandas))

    def test_xport(self):
        df, meta = pyreadstat.read_xport(os.path.join(self.basic_data_folder, "sample.xpt"), output_format=self.backend)
        df.columns = [x.lower() for x in df.columns]
        self.assertTrue(df.equals(self.df_pandas))
        self.assertTrue(meta.number_columns == len(self.df_pandas.columns))
        self.assertTrue(meta.number_rows == len(self.df_pandas))
        self.assertTrue(meta.number_rows==len(df))
        self.assertTrue(meta.original_variable_informats['MYDATE'] == 'YYMMDD10.')
        #self.assertTrue(meta.creation_time==datetime(2018, 8, 14, 10, 55, 46))
        #self.assertTrue(meta.modification_time==datetime(2018, 8, 14, 10, 55, 46))

    def test_xport_v5(self):
        df, meta = pyreadstat.read_xport(os.path.join(self.basic_data_folder, "sas.xpt5"), output_format=self.backend)
        df.columns = [x.lower() for x in df.columns]
        self.assertTrue(df.equals(self.xptv5v8))
        self.assertTrue(meta.number_rows==len(df))

    def test_xport_v8(self):
        df, meta = pyreadstat.read_xport(os.path.join(self.basic_data_folder, "sas.xpt8"), output_format=self.backend)
        self.assertTrue(df.equals(self.xptv5v8))
        self.assertTrue(meta.number_rows==len(df))

    def test_xport_metaonly(self):
        df, meta = pyreadstat.read_xport(os.path.join(self.basic_data_folder, "sample.xpt"), output_format=self.backend)
        df2, meta2 = pyreadstat.read_xport(os.path.join(self.basic_data_folder, "sample.xpt"), metadataonly=True, output_format=self.backend)
        self.assertTrue(len(df2)==0)
        self.assertTrue(meta.number_columns == meta2.number_columns)
        self.assertTrue(meta2.number_rows is None)
        self.assertTrue(meta.column_names == meta2.column_names)
        self.assertTrue(meta.column_labels == meta2.column_labels)

    def test_xport_usecols(self):
        # Currently readstat does not support skipping cols for XPT files,
        usecols = [x.upper() for x in self.usecols]
        df, meta = pyreadstat.pyreadstat.read_xport(os.path.join(self.basic_data_folder, "sample.xpt"), usecols=usecols, output_format=self.backend)
        df.columns = [x.lower() for x in df.columns]
        self.assertTrue(df.equals(self.df_usecols))
        self.assertTrue(meta.number_columns == len(self.usecols))

    def test_xport_nodates(self):
        df, meta = pyreadstat.read_xport(os.path.join(self.basic_data_folder, "sample.xpt"), disable_datetime_conversion=True, output_format=self.backend)
        df.columns = [x.lower() for x in df.columns]
        self.assertTrue(df.equals(self.df_nodates_sastata))

    def test_xport_chunks(self):
        df, meta = pyreadstat.read_xport(os.path.join(self.basic_data_folder, "sample.xpt"), row_limit = 2, row_offset =1, output_format=self.backend)
        df.columns = [x.lower() for x in df.columns]
        df_pandas = nw.from_native(self.df_pandas)[1:3].to_native()
        if self.backend == "pandas":
            df_pandas = df_pandas.reset_index(drop=True)
            df_pandas["dtime"] = pd.to_datetime(df_pandas["dtime"])
        self.assertTrue(df.equals(df_pandas))
        self.assertTrue(meta.number_columns == len(self.df_pandas.columns))
        self.assertTrue(meta.number_rows == len(df_pandas))

    def test_dta(self):
        # discard dtime and arrange time
        df, meta = pyreadstat.read_dta(os.path.join(self.basic_data_folder, "sample.dta"), output_format=self.backend)
        df_pandas = nw.from_native(self.df_pandas).clone()
        df_pandas = df_pandas.with_columns(nw.col("myord", "mylabl").cast(nw.Int64))
        df_pandas = df_pandas.to_native()
        self.assertTrue(df.equals(df_pandas))
        self.assertTrue(meta.number_columns == len(df_pandas.columns))
        self.assertTrue(meta.number_rows == len(df_pandas))
        self.assertTrue(meta.readstat_variable_types["mychar"]=="string")
        self.assertTrue(meta.readstat_variable_types["myord"]=="int8")
        self.assertTrue(meta.readstat_variable_types["dtime"]=="double")
        #self.assertTrue(meta.creation_time==datetime(2018, 12, 17, 14, 53))
        #self.assertTrue(meta.modification_time==datetime(2018, 12, 17, 14, 53))

    def test_dta_metaonly(self):
        df, meta = pyreadstat.read_dta(os.path.join(self.basic_data_folder, "sample.dta"), output_format=self.backend)
        df2, meta2 = pyreadstat.read_dta(os.path.join(self.basic_data_folder, "sample.dta"), metadataonly=True, output_format=self.backend)
        self.assertTrue(len(df2)==0)
        self.assertTrue(meta.number_columns == meta2.number_columns)
        self.assertTrue(meta.number_rows == meta2.number_rows)
        self.assertTrue(meta.column_names == meta2.column_names)
        self.assertTrue(meta.column_labels == meta2.column_labels)

    def test_dta_usecols(self):
        df, meta = pyreadstat.read_dta(os.path.join(self.basic_data_folder, "sample.dta"), usecols=self.usecols, output_format=self.backend)
        #df_pandas = self.df_usecols.copy()
        df_pandas = nw.from_native(self.df_usecols).clone()
        #df_pandas["myord"] = df_pandas["myord"].astype(np.int64)
        df_pandas = df_pandas.with_columns(nw.col("myord").cast(nw.Int64))
        df_pandas = df_pandas.to_native()
        self.assertTrue(df.equals(df_pandas))
        self.assertTrue(meta.number_columns == len(self.usecols))
        self.assertTrue(meta.column_names == self.usecols)

    def test_dta_nodates(self):
        df, meta = pyreadstat.read_dta(os.path.join(self.basic_data_folder,"sample.dta"), disable_datetime_conversion=True, output_format=self.backend)
        #df_pandas = self.df_nodates_sastata
        df_pandas = nw.from_native(self.df_nodates_sastata)
        df_pandas = df_pandas.with_columns(nw.col("myord", "mylabl").cast(nw.Int64))
        df_pandas = df_pandas.with_columns(nw.col("dtime", "mytime")*1000)
        df_pandas = df_pandas.to_native()
        self.assertTrue(df.equals(df_pandas))

    def test_dta_chunks(self):
        # discard dtime and arrange time
        df, meta = pyreadstat.read_dta(os.path.join(self.basic_data_folder, "sample.dta"), row_limit = 2, row_offset =1, output_format = self.backend)
        df_pandas = nw.from_native(self.df_pandas)[1:3]
        df_pandas = df_pandas.with_columns(nw.col("myord", "mylabl").cast(nw.Int64))
        df_pandas = df_pandas.to_native()
        if self.backend == "pandas":
            df_pandas = df_pandas.reset_index(drop=True)
            df_pandas["dtime"] = pd.to_datetime(df_pandas["dtime"])
        self.assertTrue(df.equals(df_pandas))
        self.assertTrue(meta.number_columns == len(df_pandas.columns))
        self.assertTrue(meta.number_rows == len(df_pandas))

    def test_sav(self):
        df, meta = pyreadstat.read_sav(os.path.join(self.basic_data_folder, "sample.sav"), output_format=self.backend)
        self.assertTrue(df.equals(self.df_pandas))
        self.assertTrue(meta.number_columns == len(self.df_pandas.columns))
        self.assertTrue(meta.number_rows == len(self.df_pandas))
        self.assertTrue(len(meta.notes)>0)
        self.assertTrue(meta.variable_display_width["mychar"]==9)
        self.assertTrue(meta.variable_storage_width["mychar"] == 1)
        self.assertTrue(meta.variable_measure["mychar"]=="nominal")
        self.assertTrue(meta.readstat_variable_types["mychar"]=="string")
        self.assertTrue(meta.readstat_variable_types["myord"]=="double")
        #self.assertTrue(meta.creation_time==datetime(2018, 8, 16, 17, 22, 33))
        #self.assertTrue(meta.modification_time==datetime(2018, 8, 16, 17, 22, 33))

    def test_sav_metaonly(self):
        df, meta = pyreadstat.read_sav(os.path.join(self.basic_data_folder, "sample.sav"), output_format=self.backend)
        df2, meta2 = pyreadstat.read_sav(os.path.join(self.basic_data_folder, "sample.sav"), metadataonly=True, output_format=self.backend)
        self.assertTrue(len(df2)==0)
        self.assertTrue(meta.number_columns == meta2.number_columns)
        self.assertTrue(meta.number_rows == meta2.number_rows)
        self.assertTrue(meta.column_names == meta2.column_names)
        self.assertTrue(meta.column_labels == meta2.column_labels)
        self.assertTrue(len(meta2.notes) > 0)

    def test_sav_formatted(self):
        df, meta = pyreadstat.read_sav(os.path.join(self.basic_data_folder, "sample.sav"), apply_value_formats=True, formats_as_category=True, output_format=self.backend)
        self.assertTrue(df.equals(self.df_pandas_formatted))
        self.assertTrue(meta.number_columns == len(self.df_pandas_formatted.columns))
        self.assertTrue(meta.number_rows == len(self.df_pandas_formatted))
        self.assertTrue(len(meta.notes) > 0)

    def test_sav_usecols(self):
        df, meta = pyreadstat.read_sav(os.path.join(self.basic_data_folder, "sample.sav"), usecols=self.usecols, output_format=self.backend)
        self.assertTrue(df.equals(self.df_usecols))
        self.assertTrue(meta.number_columns == len(self.usecols))
        self.assertTrue(meta.column_names == self.usecols)

    def test_sav_missing(self):
        df, meta = pyreadstat.read_sav(os.path.join(self.basic_data_folder, "sample_missing.sav"), output_format=self.backend)
        self.assertTrue(df.equals(self.df_missing_sav))
        self.assertTrue(meta.missing_ranges == {})
        df_user, meta_user = pyreadstat.read_sav(os.path.join(self.basic_data_folder, "sample_missing.sav"), user_missing=True, output_format=self.backend)
        self.assertTrue(df_user.equals(self.df_user_missing_sav))
        self.assertTrue(meta_user.missing_ranges['mynum'][0]=={'lo': 2000.0, 'hi': 3000.0})
        # user missing with usecols
        df_user, meta_user = pyreadstat.read_sav(os.path.join(self.basic_data_folder, "sample_missing.sav"), user_missing=True, usecols=["mynum", "mylabl"], output_format=self.backend)
        df_sub = self.df_user_missing_sav[["mynum", "mylabl"]]
        self.assertTrue(df_user.equals(df_sub))

    def test_sav_nodates(self):
        df, meta = pyreadstat.read_sav(os.path.join(self.basic_data_folder, "sample.sav"), disable_datetime_conversion=True, output_format=self.backend)
        self.assertTrue(df.equals(self.df_nodates_spss))

    def test_sav_chunks(self):
        df, meta = pyreadstat.read_sav(os.path.join(self.basic_data_folder, "sample.sav"), row_limit = 2, row_offset =1, output_format=self.backend)
        df_pandas = nw.from_native(self.df_pandas)[1:3].to_native()
        if self.backend == "pandas":
            #df_pandas = self.df_pandas.iloc[1:3,:].reset_index(drop=True)
            df_pandas = df_pandas.reset_index(drop=True)
            df_pandas["dtime"] = pd.to_datetime(df_pandas["dtime"])
        self.assertTrue(df.equals(df_pandas))
        self.assertTrue(meta.number_columns == len(df_pandas.columns))
        self.assertTrue(meta.number_rows == len(df_pandas))
        self.assertTrue(len(meta.notes)>0)
        self.assertTrue(meta.variable_display_width["mychar"]==9)
        self.assertTrue(meta.variable_storage_width["mychar"] == 1)
        self.assertTrue(meta.variable_measure["mychar"]=="nominal")
    
    def test_sav_expand(self):
        src = os.path.join(self.basic_data_folder, "sample.sav")
        dst = "~/sample.sav"
        shutil.copyfile(src, os.path.expanduser(dst))
        df, meta = pyreadstat.read_sav(dst, output_format=self.backend)
        os.remove(os.path.expanduser(dst))
        self.assertTrue(df.equals(self.df_pandas))
       
    def test_zsav(self):
        df, meta = pyreadstat.read_sav(os.path.join(self.basic_data_folder, "sample.zsav"), output_format=self.backend)
        self.assertTrue(df.equals(self.df_pandas))
        self.assertTrue(meta.number_columns == len(self.df_pandas.columns))
        self.assertTrue(meta.number_rows == len(self.df_pandas))
        self.assertTrue(len(meta.notes) > 0)

    def test_zsav_metaonly(self):
        df, meta = pyreadstat.read_sav(os.path.join(self.basic_data_folder, "sample.zsav"), output_format=self.backend)
        df2, meta2 = pyreadstat.read_sav(os.path.join(self.basic_data_folder, "sample.sav"), metadataonly=True, output_format=self.backend)
        self.assertTrue(len(df2)==0)
        self.assertTrue(meta.number_columns == meta2.number_columns)
        self.assertTrue(meta.number_rows == meta2.number_rows)
        self.assertTrue(meta.column_names == meta2.column_names)
        self.assertTrue(meta.column_labels == meta2.column_labels)
        self.assertTrue(len(meta2.notes) > 0)

    def test_zsav_formatted(self):
        df, meta = pyreadstat.read_sav(os.path.join(self.basic_data_folder, "sample.zsav"), apply_value_formats=True, formats_as_category=True, output_format=self.backend)
        self.assertTrue(df.equals(self.df_pandas_formatted))
        self.assertTrue(meta.number_columns == len(self.df_pandas_formatted.columns))
        self.assertTrue(meta.number_rows == len(self.df_pandas_formatted))
        self.assertTrue(len(meta.notes) > 0)

    def test_zsav_usecols(self):
        df, meta = pyreadstat.read_sav(os.path.join(self.basic_data_folder, "sample.zsav"), usecols=self.usecols, output_format=self.backend)
        self.assertTrue(df.equals(self.df_usecols))
        self.assertTrue(meta.number_columns == len(self.usecols))
        self.assertTrue(meta.column_names == self.usecols)

    def test_zsav_nodates(self):
        df, meta = pyreadstat.read_sav(os.path.join(self.basic_data_folder, "sample.zsav"), disable_datetime_conversion=True, output_format=self.backend)
        self.assertTrue(df.equals(self.df_nodates_spss))

    def test_zsav_chunks(self):
        df, meta = pyreadstat.read_sav(os.path.join(self.basic_data_folder, "sample.zsav"), row_limit = 2, row_offset =1, output_format=self.backend)
        df_pandas = nw.from_native(self.df_pandas)[1:3].to_native()
        if self.backend == "pandas":
            df_pandas = df_pandas.reset_index(drop=True)
            df_pandas["dtime"] = pd.to_datetime(df_pandas["dtime"])
        self.assertTrue(df.equals(df_pandas))
        self.assertTrue(meta.number_columns == len(df_pandas.columns))
        self.assertTrue(meta.number_rows == len(df_pandas))
        self.assertTrue(len(meta.notes)>0)
        self.assertTrue(meta.variable_display_width["mychar"]==9)
        self.assertTrue(meta.variable_storage_width["mychar"] == 1)
        self.assertTrue(meta.variable_measure["mychar"]=="nominal")

    def test_por(self):
        df, meta = pyreadstat.read_por(os.path.join(self.basic_data_folder, "sample.por"), output_format=self.backend)
        df_pandas_por = self.df_pandas
        df.columns = [x.lower() for x in df.columns]
        self.assertTrue(df.equals(df_pandas_por))
        self.assertTrue(meta.number_columns == len(self.df_pandas.columns))
        self.assertTrue(meta.number_rows == len(df_pandas_por))
        self.assertTrue(len(meta.notes) > 0)
        #self.assertTrue(meta.creation_time==datetime(2018, 12, 16, 17, 28, 21))
        #self.assertTrue(meta.modification_time==datetime(2018, 12, 16, 17, 28, 21))

    def test_por_formatted(self):
        df, meta = pyreadstat.read_por(os.path.join(self.basic_data_folder, "sample.por"), apply_value_formats=True, formats_as_category=True, output_format=self.backend)
        df_pandas_por = self.df_pandas_formatted
        df.columns = [x.lower() for x in df.columns]
        self.assertTrue(df.equals(df_pandas_por))
        self.assertTrue(meta.number_columns == len(self.df_pandas_formatted.columns))
        self.assertTrue(meta.number_rows == len(df_pandas_por))
        self.assertTrue(len(meta.notes) > 0)

    def test_por_metaonly(self):
        df, meta = pyreadstat.read_por(os.path.join(self.basic_data_folder, "sample.por"), output_format=self.backend)
        df2, meta2 = pyreadstat.read_por(os.path.join(self.basic_data_folder, "sample.por"), metadataonly=True, output_format=self.backend)
        self.assertTrue(len(df2)==0)
        self.assertTrue(meta.number_columns == meta2.number_columns)
        self.assertTrue(meta2.number_rows is None)
        self.assertTrue(meta.column_names == meta2.column_names)
        self.assertTrue(meta.column_labels == meta2.column_labels)
        self.assertTrue(len(meta2.notes) > 0)

    def test_por_usecols(self):
        df, meta = pyreadstat.read_por(os.path.join(self.basic_data_folder, "sample.por"),  usecols=["MYNUM"], output_format=self.backend)
        df_pandas_por = nw.from_native(self.df_pandas).select("mynum").to_native()
        #df_pandas_por = self.df_pandas[["mynum"]]
        df.columns = [x.lower() for x in df.columns]
        self.assertTrue(df.equals(df_pandas_por))
        self.assertTrue(meta.number_columns == len(df_pandas_por.columns))

    def test_por_nodates(self):
        df, meta = pyreadstat.read_por(os.path.join(self.basic_data_folder, "sample.por"), disable_datetime_conversion=True, output_format=self.backend)
        df.columns = [x.lower() for x in df.columns]
        self.assertTrue(df.equals(self.df_nodates_spss))

    def test_por_chunks(self):
        df, meta = pyreadstat.read_por(os.path.join(self.basic_data_folder, "sample.por"), row_limit = 2, row_offset =1, output_format=self.backend)
        df_pandas_por = nw.from_native(self.df_pandas)[1:3].to_native()
        if self.backend == "pandas":
            df_pandas_por = df_pandas_por.reset_index(drop=True)
            df_pandas_por['dtime'] = pd.to_datetime(df_pandas_por.dtime)
        df.columns = [x.lower() for x in df.columns]
        self.assertTrue(df.equals(df_pandas_por))
        self.assertTrue(meta.number_columns == len(self.df_pandas.columns))
        self.assertTrue(meta.number_rows == len(df_pandas_por))
        self.assertTrue(len(meta.notes) > 0)

    def test_sas_catalog_win(self):
        """these sas7bdat and sasbcat where produced on windows, probably 32 bit"""
        dat = os.path.join(self.catalog_data_folder, "test_data_win.sas7bdat")
        cat = os.path.join(self.catalog_data_folder, "test_formats_win.sas7bcat")
        df, meta = pyreadstat.read_sas7bdat(dat, catalog_file=cat, output_format=self.backend)
        self.assertTrue(df.equals(self.df_sas_format))

    def test_sas_catalog_linux(self):
        """these sas7bdat and sasbcat where produced on linux 64 bit"""
        dat = os.path.join(self.catalog_data_folder, "test_data_linux.sas7bdat")
        cat = os.path.join(self.catalog_data_folder, "test_formats_linux.sas7bcat")
        df, meta = pyreadstat.read_sas7bdat(dat, catalog_file=cat, output_format=self.backend)
        self.assertTrue(df.equals(self.df_sas_format))

    def test_sas_dates(self):
        sas_file = os.path.join(self.basic_data_folder, "dates.sas7bdat")
        df_sas, meta = pyreadstat.read_sas7bdat(sas_file, output_format=self.backend)
        self.assertTrue(df_sas.equals(self.df_sas_dates))

    def test_sas_dates_as_pandas(self):
        sas_file = os.path.join(self.basic_data_folder, "dates.sas7bdat")
        df_sas, meta = pyreadstat.read_sas7bdat(sas_file, dates_as_pandas_datetime=True, output_format=self.backend)
        self.assertTrue(df_sas.equals(self.df_sas_dates_as_pandas))

    def test_sas_fractional_seconds(self):
        sas_file = os.path.join(self.basic_data_folder, "fractional_seconds.sas7bdat")
        df_sas, meta = pyreadstat.read_sas7bdat(sas_file, output_format=self.backend)
        self.assertTrue(df_sas.equals(self.df_sas_fractional_seconds))


    def test_sas_user_missing(self):
        sas_file = os.path.join(self.missing_data_folder, "missing_test.sas7bdat")
        cat_file = os.path.join(self.missing_data_folder, "missing_formats.sas7bcat")
        unformatted_csv = os.path.join(self.missing_data_folder, "missing_unformatted.csv")
        formatted_csv = os.path.join(self.missing_data_folder, "missing_sas_formatted.csv")
        labeled_csv = os.path.join(self.missing_data_folder, "missing_sas_labeled.csv")
        
        df_sas, meta = pyreadstat.read_sas7bdat(sas_file, output_format=self.backend)
        kwds = {}
        if self.backend == "polars":
            kwds["null_values"] = "NaN"
        df_csv = nw.read_csv(unformatted_csv, backend=self.backend, **kwds).to_native()
        self.assertTrue(df_sas.equals(df_csv))
        
        df_sas, meta = pyreadstat.read_sas7bdat(sas_file, user_missing=True, output_format=self.backend)
        df_csv = nw.read_csv(formatted_csv, backend=self.backend, **kwds).to_native()
        self.assertTrue(df_sas.equals(df_csv))
        missing_user_values = {'var1':['A'],'var2': ['B'], 'var3':['C'], 'var4':['X'], 'var5':['Y'], 
        'var6':['Z'], 'var7':['_']}
        self.assertDictEqual(meta.missing_user_values, missing_user_values)

        df_sas, meta = pyreadstat.read_sas7bdat(sas_file,
                            catalog_file=cat_file, user_missing=True,
                            formats_as_category=False, output_format=self.backend)
        df_csv = nw.read_csv(labeled_csv, backend=self.backend, **kwds).to_native()
        self.assertTrue(df_sas.equals(df_csv))
        
    def test_dta_user_missing(self):
        dta_file = os.path.join(self.missing_data_folder, "missing_test.dta")
        unformatted_csv = os.path.join(self.missing_data_folder, "missing_unformatted.csv")
        formatted_csv = os.path.join(self.missing_data_folder, "missing_dta_formatted.csv")
        labeled_csv = os.path.join(self.missing_data_folder, "missing_dta_labeled.csv")
        
        df_sas, meta = pyreadstat.read_dta(dta_file, output_format=self.backend)
        kwds = {}
        if self.backend == "polars":
            kwds["null_values"] = "NaN"
        df_csv = nw.read_csv(unformatted_csv, backend=self.backend, **kwds).to_native()
        self.assertTrue(df_sas.equals(df_csv))
        
        df_sas, meta = pyreadstat.read_dta(dta_file, user_missing=True, output_format=self.backend)
        df_csv = nw.read_csv(formatted_csv, backend=self.backend, **kwds).to_native()
        self.assertTrue(df_sas.equals(df_csv))
        missing_user_values = {'var1':['a'],'var2': ['b'], 'var3':['c'], 'var4':['x'], 'var5':['y'], 'var6':['z']}
        self.assertDictEqual(meta.missing_user_values, missing_user_values)
        
        df_sas, meta = pyreadstat.read_dta(dta_file,
                            apply_value_formats=True, user_missing=True,
                            formats_as_category=False, output_format=self.backend)
        df_csv = nw.read_csv(labeled_csv, backend=self.backend, **kwds).to_native()
        self.assertTrue(df_sas.equals(df_csv))

        
    def test_sav_user_missing(self):
        sav_file = os.path.join(self.missing_data_folder, "missing_test.sav")
        unformatted_csv = os.path.join(self.missing_data_folder, "missing_sav_unformatted.csv")
        formatted_csv = os.path.join(self.missing_data_folder, "missing_sav_formatted.csv")
        labeled_csv = os.path.join(self.missing_data_folder, "missing_sav_labeled.csv")
        
        df_sas, meta = pyreadstat.read_sav(sav_file, output_format=self.backend)
        kwds = {}
        if self.backend == "polars":
            kwds["null_values"] = "NaN"
        df_csv = nw.read_csv(unformatted_csv, backend=self.backend, **kwds).to_native()
        self.assertTrue(df_sas.equals(df_csv))
        
        df_sas, meta = pyreadstat.read_sav(sav_file, user_missing=True, output_format=self.backend)
        df_csv = nw.read_csv(formatted_csv, backend=self.backend, **kwds).to_native()
        self.assertTrue(df_sas.equals(df_csv))
        
        df_sas, meta = pyreadstat.read_sav(sav_file,
                            apply_value_formats=True, user_missing=True,
                            formats_as_category=False, output_format=self.backend)
        df_sas = nw.from_native(df_sas)
        # in pandas the column will be object with 'missing' and 2.0
        if self.backend == "pandas":
            df_sas = df_sas.with_columns(nw.when(nw.col('var1')==2.0).then(nw.lit('2')).otherwise(nw.col('var1')).alias('var1')).to_native()
        # in polars it will be a string column with 'missing and '2.0'
        else:
            new_ser = nw.new_series(name="var1", values=[str(x) for x in df_sas["var1"]], dtype=nw.String, backend=self.backend)
            df_sas = df_sas.with_columns(new_ser.alias("var1"))
            df_sas = df_sas.with_columns(nw.when(nw.col('var1')=='2.0').then(nw.lit('2')).otherwise(nw.col('var1')).alias('var1')).to_native()
        df_csv = nw.read_csv(labeled_csv, backend=self.backend, **kwds).to_native()
        self.assertTrue(df_sas.equals(df_csv))
        
    def test_sav_missing_char(self):
        df, meta = pyreadstat.read_sav(os.path.join(self.missing_data_folder, "missing_char.sav"), output_format=self.backend)
        if self.backend == "pandas":
            temp = np.nan
        else:
            temp = None
        mdf = nw.from_dict({"mychar": [temp, "a"]}, backend=self.backend).to_native()
        self.assertTrue(df.equals(mdf))
        self.assertTrue(meta.missing_ranges == {})
        df2, meta2 = pyreadstat.read_sav(os.path.join(self.missing_data_folder, "missing_char.sav"), user_missing=True, output_format=self.backend)
        mdf2 = nw.from_dict({"mychar": [ "Z", "a"]}, backend=self.backend).to_native()
        self.assertTrue(df2.equals(mdf2))
        self.assertTrue(meta2.missing_ranges['mychar'][0]=={'lo': "Z", 'hi': "Z"})

    # test reading metadata for multiple response data
    def test_sav_multiple_response(self):
        """Assert MR data is correctly read from sav into metadata."""
        _, meta = pyreadstat.read_sav(os.path.join(self.mr_data_folder, "simple_alltypes.sav"), output_format=self.backend)
        assert meta.mr_sets == {
            "categorical_array": {
                "type": "C",
                "is_dichotomy": False,
                "counted_value": None,
                "label": "",
                "variable_list": ["ca_subvar_1", "ca_subvar_2", "ca_subvar_3"]
            },
            "mymrset": {
                "type": "D",
                "is_dichotomy": True,
                "counted_value": 1,
                "label": "My multiple response set",
                "variable_list": ["bool1", "bool2", "bool3"]
            }
        }
    
    def test_sav_without_multiple_response(self):
        """Assert MR data is read as empty dict when not present in sav."""
        _, meta = pyreadstat.read_sav(os.path.join(self.missing_data_folder, "missing_char.sav"), output_format=self.backend)
        assert meta.mr_sets == {}


    def test_read_three_columns_with_same_name(self):
        """Every duplicated column name must get its own new name, so that no
        column is lost when building the data frame."""
        df = pd.DataFrame({"qa": [1.0], "qb": [2.0], "qc": [3.0]})
        path = os.path.join(self.write_folder, "same_name_three_times.dta")
        pyreadstat.write_dta(df, path)
        with open(path, "rb") as fh:
            content = fh.read()
        self.assertEqual(content.count(b"qb\x00"), 1)
        self.assertEqual(content.count(b"qc\x00"), 1)
        content = content.replace(b"qb\x00", b"qa\x00").replace(b"qc\x00", b"qa\x00")
        with open(path, "wb") as fh:
            fh.write(content)
        with self.assertWarns(UserWarning):
            df_read, meta = pyreadstat.read_dta(path, output_format=self.backend)
        expected_names = ["qa", "qa_duplicated1", "qa_duplicated2"]
        self.assertListEqual(meta.column_names, expected_names)
        self.assertListEqual(list(df_read.columns), expected_names)
        self.assertListEqual([df_read[name][0] for name in expected_names], [1.0, 2.0, 3.0])

    # read in chunks

    def test_chunk_reader(self):
        fpath = os.path.join(self.basic_data_folder, "sample.sas7bdat")
        reader = pyreadstat.read_file_in_chunks(pyreadstat.read_sas7bdat, fpath, chunksize= 2, offset=1, limit=2, disable_datetime_conversion=True, output_format=self.backend)
        
        for df, meta in reader:
            pass
        
        currow = nw.from_native(self.df_nodates_sastata)[1:3].to_native()
        if self.backend == "pandas":
            currow = currow.reset_index(drop=True)
        self.assertTrue(df.equals(currow))

    def test_chunk_reader_rejects_nonpositive_chunksize(self):
        path = os.path.join(self.basic_data_folder, "sample.sav")
        for chunksize in (0, -1):
            with self.subTest(chunksize=chunksize):
                reader = pyreadstat.read_file_in_chunks(pyreadstat.read_sav, path, chunksize=chunksize, output_format=self.backend)
                with self.assertRaisesRegex(ValueError, "chunksize"):
                    next(reader)

    def test_chunk_reader_limit_not_multiple_of_chunksize(self):
        # the last chunk should stop at offset+limit instead of reading a full chunksize
        fpath = os.path.join(self.basic_data_folder, "sample.sas7bdat")
        reader = pyreadstat.read_file_in_chunks(pyreadstat.read_sas7bdat, fpath, chunksize=2, offset=1, limit=3, disable_datetime_conversion=True, output_format=self.backend)
        alldfs = [nw.from_native(df) for df, meta in reader]
        self.assertEqual([len(df) for df in alldfs], [2, 1])
        df = nw.concat(alldfs, how='vertical').to_native()
        currow = nw.from_native(self.df_nodates_sastata)[1:4].to_native()
        if self.backend == "pandas":
            df = df.reset_index(drop=True)
            currow = currow.reset_index(drop=True)
        self.assertTrue(df.equals(currow))

    def test_chunk_reader_dict_stops_at_eof_without_row_count(self):
        for read, filename in ((pyreadstat.read_xport, "sample.xpt"), (pyreadstat.read_por, "sample.por")):
            with self.subTest(filename=filename):
                path = os.path.join(self.basic_data_folder, filename)
                reader = pyreadstat.read_file_in_chunks(read, path, chunksize=2, output_format="dict")
                for size in (2, 2, 1):
                    chunk, _ = next(reader)
                    self.assertEqual(len(next(iter(chunk.values()))), size)
                with self.assertRaises(StopIteration):
                    next(reader)

    # read multiprocessing
    def test_multiprocess_reader(self):
        fpath = os.path.join(self.basic_data_folder, "sample_large.sav")
        df_multi, meta_multi = pyreadstat.read_file_multiprocessing(pyreadstat.read_sav, fpath, output_format=self.backend) 
        df_single, meta_single = pyreadstat.read_sav(fpath, output_format=self.backend)
        self.assertTrue(df_multi.equals(df_single))
        self.assertEqual(meta_multi.number_rows, meta_single.number_rows)

    def test_multiprocess_reader_sparse_columns(self):
        if self.backend != "polars":
            self.skipTest("Polars null column inference")
        data = pd.DataFrame({
            "number": [None] * 4 + [1.5, 2.5, 3.5, 4.5],
            "empty": [float("nan")] * 8,
            "text": [""] * 4 + ["one", "two", "three", "four"],
            "stamp": pd.to_datetime([None] * 4 + ["2025-01-01"] * 4),
            "day": [None] * 4 + [date(2025, 1, 1)] * 4,
            "clock": [None] * 4 + [datetime(2025, 1, 1, 12, 30).time()] * 4,
        })
        with tempfile.TemporaryDirectory() as directory, patch(
            "pyreadstat.pyreadstat.mp.Pool", mp.get_context("spawn").Pool,
        ):
            path = os.path.join(directory, "sparse.sav")
            for reverse in (False, True):
                with self.subTest(reverse=reverse):
                    frame = data.iloc[::-1] if reverse else data
                    pyreadstat.write_sav(frame, path, missing_ranges={"text": [""]})
                    for selection in ({}, {"row_offset": 1, "row_limit": 6},
                                      {"row_offset": 0, "row_limit": 4}):
                        with self.subTest(selection=selection):
                            expected, meta = pyreadstat.read_sav(
                                path, output_format=self.backend, **selection,
                            )
                            actual, actual_meta = pyreadstat.read_file_multiprocessing(
                                pyreadstat.read_sav, path, num_processes=2,
                                output_format=self.backend, **selection,
                            )
                            self.assertTrue(actual.equals(expected))
                            self.assertEqual(actual_meta.column_names, meta.column_names)
                            self.assertEqual(actual_meta.number_rows, len(data))
                            if self.backend == "polars":
                                self.assertEqual(actual.schema, expected.schema)

    def test_multiprocess_reader_sparse_value_labels(self):
        if self.backend != "polars":
            self.skipTest("Polars null column inference")
        data = pd.DataFrame({"value": [None] * 4 + [1.0] * 4})
        with tempfile.TemporaryDirectory() as directory, patch(
            "pyreadstat.pyreadstat.mp.Pool", mp.get_context("spawn").Pool,
        ):
            path = os.path.join(directory, "labels.sav")
            pyreadstat.write_sav(data, path, variable_value_labels={"value": {1: "one"}})
            for categorical in (False, True):
                with self.subTest(categorical=categorical):
                    kwargs = dict(output_format=self.backend, apply_value_formats=True,
                                  formats_as_category=categorical)
                    expected, _ = pyreadstat.read_sav(path, **kwargs)
                    actual, _ = pyreadstat.read_file_multiprocessing(
                        pyreadstat.read_sav, path, num_processes=2, **kwargs,
                    )
                    self.assertTrue(actual.equals(expected))
                    if self.backend == "polars":
                        self.assertEqual(actual.schema, expected.schema)

    def test_chunk_reader_multiprocess(self):
        fpath = os.path.join(self.basic_data_folder, "sample_large.sav")
        reader = pyreadstat.read_file_in_chunks(pyreadstat.read_sav, fpath, chunksize= 50, multiprocess=True, output_format=self.backend)
        alldfs = list()
        for df, meta in reader:
            alldfs.append(nw.from_native(df))
        df_multi = nw.concat(alldfs, how='vertical').to_native() 
        if self.backend == "pandas":
            df_multi = df_multi.reset_index(drop=True)
        df_single, meta_single = pyreadstat.read_sav(fpath, output_format=self.backend)
        self.assertTrue(df_multi.equals(df_single))

    def test_chunk_reader_multiprocess_dict(self):
        fpath = os.path.join(self.basic_data_folder, "sample_large.sav")
        reader = pyreadstat.read_file_in_chunks(pyreadstat.read_sav, fpath, chunksize= 50, multiprocess=True, output_format='dict')
        alldfs = list()
        for chunkdict, meta in reader:
            #if self.backend != "pandas":
                # we need lists not numpy arrays for polars!
                #chunkdict = {k:v.tolist() for k,v in chunkdict.items()}
            df = nw.from_dict(chunkdict, backend=self.backend)
            alldfs.append(df)
        df_multi = nw.concat(alldfs, how='vertical').to_native() 
        if self.backend == "pandas":
            df_multi = df_multi.reset_index(drop=True)
        df_single, meta_single = pyreadstat.read_sav(fpath, output_format=self.backend)
        self.assertTrue(df_multi.equals(df_single))

    def test_multiprocess_reader_fewer_rows_than_processes(self):
        # some workers get 0 rows to read, they should not read the rest of the file
        fpath = os.path.join(self.basic_data_folder, "sample_large.sav")
        df_multi, meta_multi = pyreadstat.read_file_multiprocessing(pyreadstat.read_sav, fpath, num_processes=4, row_offset=10, row_limit=3, output_format=self.backend)
        df_single, meta_single = pyreadstat.read_sav(fpath, row_offset=10, row_limit=3, output_format=self.backend)
        self.assertTrue(df_multi.equals(df_single))

    def test_chunk_reader_multiprocess_chunksize_smaller_than_processes(self):
        fpath = os.path.join(self.basic_data_folder, "sample_large.sav")
        reader = pyreadstat.read_file_in_chunks(pyreadstat.read_sav, fpath, chunksize=2, offset=0, limit=4, multiprocess=True, num_processes=4, output_format=self.backend)
        alldfs = list()
        for df, meta in reader:
            alldfs.append(nw.from_native(df))
        df_multi = nw.concat(alldfs, how='vertical').to_native()
        if self.backend == "pandas":
            df_multi = df_multi.reset_index(drop=True)
        df_single, meta_single = pyreadstat.read_sav(fpath, row_offset=0, row_limit=4, output_format=self.backend)
        self.assertTrue(df_multi.equals(df_single))

    def test_chunk_reader_dict_multiprocess_stops_at_eof_without_row_count(self):
        for read, filename in ((pyreadstat.read_xport, "sample.xpt"), (pyreadstat.read_por, "sample.por")):
            with self.subTest(filename=filename):
                path = os.path.join(self.basic_data_folder, filename)
                reader = pyreadstat.read_file_in_chunks(
                    read, path, chunksize=2, multiprocess=True, num_processes=2, num_rows=100, output_format="dict"
                )
                for size in (2, 2, 1):
                    chunk, _ = next(reader)
                    self.assertEqual(len(next(iter(chunk.values()))), size)
                with self.assertRaises(StopIteration):
                    next(reader)

    def test_multiprocess_reader_xport(self):
        fpath = os.path.join(self.basic_data_folder, "sample.xpt")
        # num_rows is larger than the real number of rows, so the second process reads an empty chunk
        df_multi, meta_multi = pyreadstat.read_file_multiprocessing(pyreadstat.read_xport, fpath, num_processes=2, num_rows=1000, output_format=self.backend)
        df_single, meta_single = pyreadstat.read_xport(fpath, output_format=self.backend)
        self.assertTrue(df_multi.equals(df_single))

    def test_multiprocess_reader_all_missing_chunk(self):
        # with 4 processes the only missing value of dtime ends up alone in a chunk
        fpath = os.path.join(self.basic_data_folder, "sample.sav")
        df_multi, meta_multi = pyreadstat.read_file_multiprocessing(pyreadstat.read_sav, fpath, num_processes=4, output_format=self.backend)
        df_single, meta_single = pyreadstat.read_sav(fpath, output_format=self.backend)
        self.assertTrue(df_multi.equals(df_single))


    # writing

    def test_sav_write_basic(self):
        file_label = "basic write"
        file_note = "These are some notes"
        col_labels = ["mychar label","mynum label", "mydate label", "dtime label", None, "myord label", "mytime label"]
        variable_value_labels = {'mylabl': {1.0: 'Male', 2.0: 'Female'}, 'myord': {1.0: 'low', 2.0: 'medium', 3.0: 'high'}}
        missing_ranges = {'mychar':['a'], 'myord': [{'hi':2, 'lo':1}]}
        #variable_alignment = {'mychar':"center", 'myord':"right"}
        variable_display_width = {'mychar':20}
        variable_measure = {"mychar": "nominal"}
        path = os.path.join(self.write_folder, "basic_write.sav")
        pyreadstat.write_sav(self.df_pandas, path, file_label=file_label, column_labels=col_labels, note=file_note, 
            variable_value_labels=variable_value_labels, missing_ranges=missing_ranges, variable_display_width=variable_display_width,
            variable_measure=variable_measure) #, variable_alignment=variable_alignment)
        df, meta = pyreadstat.read_sav(path, user_missing=True, output_format=self.backend)
        self.assertTrue(df.equals(self.df_pandas))
        self.assertEqual(meta.file_label, file_label)
        self.assertListEqual(meta.column_labels, col_labels)
        self.assertEqual(meta.notes[0], file_note)
        self.assertDictEqual(meta.variable_value_labels, variable_value_labels)
        self.assertEqual(meta.variable_display_width['mychar'], variable_display_width['mychar'])
        #self.assertDictEqual(meta.variable_alignment, variable_alignment)
        self.assertEqual(meta.variable_measure["mychar"], variable_measure["mychar"])

    def test_sav_write_basic_expanduser(self):
        file_label = "basic write"
        file_note = "These are some notes"
        col_labels = ["mychar label","mynum label", "mydate label", "dtime label", None, "myord label", "mytime label"]
        variable_value_labels = {'mylabl': {1.0: 'Male', 2.0: 'Female'}, 'myord': {1.0: 'low', 2.0: 'medium', 3.0: 'high'}}
        missing_ranges = {'mychar':['a'], 'myord': [{'hi':2, 'lo':1}]}
        #variable_alignment = {'mychar':"center", 'myord':"right"}
        variable_display_width = {'mychar':20}
        variable_measure = {"mychar": "nominal"}
        path = "~/sav_expand.sav" 
        pyreadstat.write_sav(self.df_pandas, path, file_label=file_label, column_labels=col_labels, note=file_note, 
            variable_value_labels=variable_value_labels, missing_ranges=missing_ranges, variable_display_width=variable_display_width,
            variable_measure=variable_measure) #, variable_alignment=variable_alignment)
        df, meta = pyreadstat.read_sav(path, user_missing=True, output_format=self.backend)
        os.remove(os.path.expanduser(path))
        self.assertTrue(df.equals(self.df_pandas))

    def test_zsav_write_basic(self):
        file_label = "basic write"
        file_note = "These are some notes"
        col_labels = ["mychar label","mynum label", "mydate label", "dtime label", None, "myord label", "mytime label"]
        variable_value_labels = {'mylabl': {1.0: 'Male', 2.0: 'Female'}, 'myord': {1.0: 'low', 2.0: 'medium', 3.0: 'high'}}
        missing_ranges = {'mychar':['a'], 'myord': [{'hi':2, 'lo':1}]}
        path = os.path.join(self.write_folder, "basic_write.zsav")
        pyreadstat.write_sav(self.df_pandas, path, file_label=file_label, column_labels=col_labels, compress=True, note=file_note,
                     variable_value_labels=variable_value_labels, missing_ranges=missing_ranges)
        df, meta = pyreadstat.read_sav(path, user_missing=True, output_format=self.backend)
        self.assertTrue(df.equals(self.df_pandas))
        self.assertEqual(meta.file_label, file_label)
        self.assertListEqual(meta.column_labels, col_labels)
        self.assertEqual(meta.notes[0], file_note)
        self.assertDictEqual(meta.variable_value_labels, variable_value_labels)

    def test_dta_write_basic(self):
        df_pandas = nw.from_native(self.df_pandas).clone()
        df_pandas = df_pandas.with_columns(nw.col("myord", "mylabl").cast(nw.Int32)).to_native()

        file_label = "basic write"
        col_labels = ["mychar label","mynum label", "mydate label", "dtime label", None, "myord label", "mytime label"]
        variable_value_labels = {'mylabl': {1: 'Male', 2: 'Female'}, 'myord': {1: 'low', 2: 'medium', 3: 'high'}}
        path = os.path.join(self.write_folder, "basic_write.dta")
        pyreadstat.write_dta(df_pandas, path, file_label=file_label, column_labels=col_labels, version=12, variable_value_labels=variable_value_labels)
        df, meta = pyreadstat.read_dta(path, output_format=self.backend)

        df_pandas = nw.from_native(df_pandas).with_columns(nw.col("myord", "mylabl").cast(nw.Int64)).to_native()

        self.assertTrue(df.equals(df_pandas))
        self.assertEqual(meta.file_label, file_label)
        self.assertListEqual(meta.column_labels, col_labels)
        self.assertDictEqual(meta.variable_value_labels, variable_value_labels)

    def test_dta_write_user_missing(self):
        # bug in nw, nw.Object is not translated to pd.Object
        if self.backend == "pandas":
            df_csv = pd.DataFrame.from_dict({"Var1": [3, "a"], "Var2":["a", "b"]})
            df_csv2 = pd.DataFrame.from_dict({"Var1": [3, "labeled"], "Var2":["a", "b"]})
        else:
            df_csv = nw.from_dict({"Var1": [3, "a"], "Var2":["a", "b"]}, backend=self.backend, schema={"Var1":nw.Object, "Var2":nw.String}).to_native()
            df_csv2 = nw.from_dict({"Var1": [3, "labeled"], "Var2":["a", "b"]}, backend=self.backend, schema={"Var1":nw.Object, "Var2":nw.String}).to_native()

        missing_user_values = {'Var1': ['a']}
        variable_value_labels = {'Var1':{'a':'labeled'}}
        path = os.path.join(self.write_folder, "user_missing_write.dta")
        pyreadstat.write_dta(df_csv, path, version=12, missing_user_values=missing_user_values, variable_value_labels=variable_value_labels)
        
        df_dta, meta = pyreadstat.read_dta(path, user_missing=True, output_format=self.backend)
        # in polars comparing two series of type object always gives error
        if self.backend != "pandas":
            new_ser = nw.new_series(name="Var1", values=[str(x) for x in df_csv["Var1"]], dtype=nw.String, backend=self.backend)
            df_csv = nw.from_native(df_csv).with_columns(new_ser.alias("Var1")).to_native()
            new_ser = nw.new_series(name="Var1", values=[str(x) for x in df_dta["Var1"]], dtype=nw.String, backend=self.backend)
            df_dta = nw.from_native(df_dta).with_columns(new_ser.alias("Var1")).to_native()
            
        self.assertTrue(df_csv.equals(df_dta))
        self.assertDictEqual(meta.missing_user_values, missing_user_values)
        
        df_dta2, meta2 = pyreadstat.read_dta(path, user_missing=True, apply_value_formats=True, formats_as_category=False, output_format=self.backend)
        if self.backend != "pandas":
            new_ser = nw.new_series(name="Var1", values=[str(x) for x in df_csv2["Var1"]], dtype=nw.String, backend=self.backend)
            df_csv2 = nw.from_native(df_csv2).with_columns(new_ser.alias("Var1")).to_native()
            new_ser = nw.new_series(name="Var1", values=[str(x) for x in df_dta2["Var1"]], dtype=nw.String, backend=self.backend)
            df_dta2 = nw.from_native(df_dta2).with_columns(new_ser.alias("Var1")).to_native()
        self.assertTrue(df_csv2.equals(df_dta2))


    def test_xport_write_basic_v8(self):
        file_label = "basic write"
        table_name = "TEST"
        col_labels = ["mychar label","mynum label", "mydate label", "dtime label", None, "myord label", "mytime label"]
        path = os.path.join(self.write_folder, "write.xpt")
        informats = {'mychar': '$1', 'mynum': 'BEST32', 'mydate': 'YYMMDD10', 'dtime': 'ANYDTDTM40', 'mylabl': 'BEST32', 'myord': 'BEST32', 'mytime': 'TIME20.3'}
        pyreadstat.write_xport(self.df_pandas, path, file_label=file_label, column_labels=col_labels, table_name=table_name,
                               file_format_version=8, variable_informat=informats)
        df, meta = pyreadstat.read_xport(path, output_format=self.backend)
        self.assertTrue(meta.original_variable_informats['mydate'] == 'YYMMDD10.')
        df.columns = [x.lower() for x in df.columns]

        self.assertTrue(df.equals(self.df_pandas))
        self.assertEqual(meta.file_label, file_label)
        self.assertListEqual(meta.column_labels, col_labels)
        self.assertEqual(table_name, meta.table_name)

    def test_xport_write_basic_v5(self):
        file_label = "basic write"
        table_name = "TEST"
        col_labels = ["mychar label","mynum label", "mydate label", "dtime label", None, "myord label", "mytime label"]
        path = os.path.join(self.write_folder, "write.xpt")
        pyreadstat.write_xport(self.df_pandas, path, file_label=file_label, column_labels=col_labels, table_name=table_name, file_format_version=5)
        df, meta = pyreadstat.read_xport(path, output_format=self.backend)
        df.columns = [x.lower() for x in df.columns]

        self.assertTrue(df.equals(self.df_pandas))
        self.assertEqual(meta.file_label, file_label)
        self.assertListEqual(meta.column_labels, col_labels)
        self.assertEqual(table_name, meta.table_name)

    def test_por_write_basic(self):

        file_label = "basic write"
        #file_note = "These are some notes"
        col_labels = ["mychar label","mynum label", "mydate label", "dtime label", None, "myord label", "mytime label"]
        path = os.path.join(self.write_folder, "write.por")
        pyreadstat.write_por(self.df_pandas, path, file_label=file_label, column_labels=col_labels) #, note=file_note)
        df, meta = pyreadstat.read_por(path, output_format=self.backend)
        df.columns = [x.lower() for x in df.columns]
        self.assertTrue(df.equals(self.df_pandas))
        self.assertEqual(meta.file_label, file_label)
        self.assertListEqual(meta.column_labels, col_labels)
        #self.assertEqual(meta.notes[0], file_note)


    def test_sav_write_dates(self):

        path = os.path.join(self.write_folder, "dates_write.sav")
        pyreadstat.write_sav(self.df_sas_dates2, path)
        df, meta = pyreadstat.read_sav(path, output_format=self.backend)
        self.assertTrue(df.equals(self.df_sas_dates2))

    def test_zsav_write_dates(self):

        path = os.path.join(self.write_folder, "dates_write_zsav.sav")
        pyreadstat.write_sav(self.df_sas_dates2, path, compress=True)
        df, meta = pyreadstat.read_sav(path, output_format=self.backend)
        self.assertTrue(df.equals(self.df_sas_dates2))

    def test_dta_write_dates(self):

        path = os.path.join(self.write_folder, "dates_write.dta")
        pyreadstat.write_dta(self.df_sas_dates, path)
        df, meta = pyreadstat.read_dta(path, output_format=self.backend)
        self.assertTrue(df.equals(self.df_sas_dates))

    def test_xport_write_dates(self):

        path = os.path.join(self.write_folder, "dates_write.xpt")
        pyreadstat.write_xport(self.df_sas_dates2, path)
        df, meta = pyreadstat.read_xport(path, output_format=self.backend)
        self.assertTrue(df.equals(self.df_sas_dates2))

    def test_xport_write_fractional_seconds(self):
        path = os.path.join(self.write_folder, "fractional_seconds.xpt")
        pyreadstat.write_xport(self.df_sas_fractional_seconds, path)
        df, meta = pyreadstat.read_xport(path, output_format=self.backend)
        self.assertTrue(df.equals(self.df_sas_fractional_seconds))

    def test_sav_write_charnan(self):
        path = os.path.join(self.write_folder, "charnan.sav")
        pyreadstat.write_sav(self.df_charnan, path)
        df, meta = pyreadstat.read_sav(path, output_format=self.backend)
        df2 = nw.from_native(self.df_charnan)
        if self.backend != "pandas":
            new_ser = nw.new_series(name="object", values=[str(x) if x is not None else None for x in df2["object"]], dtype=nw.String, backend=self.backend)
            df2 = df2.with_columns(new_ser.alias("object"))
        df2 = df2.with_columns(nw.col("string", "object").fill_null(""))
        df2 = df2.with_columns(nw.col("integer").cast(nw.Float64))
        if self.backend == "pandas":
            df2 = df2.with_columns(nw.col("object").cast(nw.String))
        df2 = df2.to_native()
        self.assertTrue(df2.equals(df))

    def test_zsav_write_charnan(self):
        path = os.path.join(self.write_folder, "charnan_zsav.sav")
        pyreadstat.write_sav(self.df_charnan, path, compress=True)
        df, meta = pyreadstat.read_sav(path, output_format=self.backend)
        df2 = nw.from_native(self.df_charnan)
        if self.backend != "pandas":
            new_ser = nw.new_series(name="object", values=[str(x) if x is not None else None for x in df2["object"]], dtype=nw.String, backend=self.backend)
            df2 = df2.with_columns(new_ser.alias("object"))
        df2 = df2.with_columns(nw.col("string", "object").fill_null(""))
        df2 = df2.with_columns(nw.col("integer").cast(nw.Float64))
        if self.backend == "pandas":
            df2 = df2.with_columns(nw.col("object").cast(nw.String))
        df2 = df2.to_native()
        self.assertTrue(df2.equals(df))

    def test_xport_write_charnan(self):
        path = os.path.join(self.write_folder, "charnan.xpt")
        pyreadstat.write_xport(self.df_charnan, path)
        df, meta = pyreadstat.read_xport(path, output_format=self.backend)
        df2 = nw.from_native(self.df_charnan)
        if self.backend != "pandas":
            new_ser = nw.new_series(name="object", values=[str(x) if x is not None else None for x in df2["object"]], dtype=nw.String, backend=self.backend)
            df2 = df2.with_columns(new_ser.alias("object"))
        df2 = df2.with_columns(nw.col("string", "object").fill_null(""))
        df2 = df2.with_columns(nw.col("integer").cast(nw.Float64))
        if self.backend == "pandas":
            df2 = df2.with_columns(nw.col("object").cast(nw.String))
        df2 = df2.to_native()
        self.assertTrue(df2.equals(df))

    def test_sav_write_object_enum_all_null(self):
        # issue 356
        if self.backend != "polars":
            self.skipTest("Polars Object and Enum dtypes")
        df_in = pl.DataFrame({"obj": [None, None, None], "enum": [None, None, None]},
                             schema={"obj": pl.Object, "enum": pl.Enum(["a", "b"])})
        path = os.path.join(self.write_folder, "object_enum_all_null.sav")
        pyreadstat.write_sav(df_in, path)
        df, meta = pyreadstat.read_sav(path, output_format=self.backend)
        expected = pl.DataFrame({"obj": ["", "", ""], "enum": ["", "", ""]})
        self.assertTrue(df.equals(expected))

    def test_sas7bdat_write_basic(self):
        file_label = "basic write"
        table_name = "TEST"
        col_labels = ["mychar label","mynum label", "mydate label", "dtime label", None, "myord label", "mytime label"]
        informats = {'mychar': '$1', 'mynum': 'BEST32', 'mydate': 'YYMMDD10', 'dtime': 'ANYDTDTM40', 'mylabl': 'BEST32', 'myord': 'BEST32', 'mytime': 'TIME20.3'}
        path = os.path.join(self.write_folder, "write.sas7bdat")
        pyreadstat.write_sas7bdat(self.df_pandas, path, file_label=file_label, column_labels=col_labels, table_name=table_name,
                                  variable_informat=informats)
        df, meta = pyreadstat.read_sas7bdat(path, output_format=self.backend)

        self.assertTrue(df.equals(self.df_pandas))
        self.assertEqual(meta.file_label, file_label)
        self.assertListEqual(meta.column_labels, col_labels)
        self.assertEqual(table_name, meta.table_name)
        self.assertEqual(meta.original_variable_informats['mydate'], 'YYMMDD10.')
        self.assertEqual(meta.original_variable_informats['mytime'], 'TIME20.3')

    def test_sas7bdat_write_compress_32bit(self):
        path = os.path.join(self.write_folder, "write_options.sas7bdat")
        # byte 32 of the header is the 64 bit alignment marker (0x33)
        # RLE compressed files carry the signature SASYZCRL, RDC compressed files SASYZCR2
        for is_64bit in (True, False):
            for compress, row_compress in ((False, False), (False, True), (True, False)):
                pyreadstat.write_sas7bdat(self.df_pandas, path, is_64bit=is_64bit, compress=compress,
                                          row_compress=row_compress)
                df, meta = pyreadstat.read_sas7bdat(path, output_format=self.backend)
                self.assertTrue(df.equals(self.df_pandas))
                with open(path, "rb") as fh:
                    raw = fh.read()
                self.assertEqual(raw[32] == 0x33, is_64bit)
                self.assertEqual(b"SASYZCRL" in raw, row_compress)
                self.assertEqual(b"SASYZCR2" in raw, compress)
        with self.assertRaises(pyreadstat.PyreadstatError):
            pyreadstat.write_sas7bdat(self.df_pandas, path, compress=True, row_compress=True)

    def test_sas7bdat_write_dates(self):
        path = os.path.join(self.write_folder, "dates_write.sas7bdat")
        pyreadstat.write_sas7bdat(self.df_sas_dates2, path)
        df, meta = pyreadstat.read_sas7bdat(path, output_format=self.backend)
        self.assertTrue(df.equals(self.df_sas_dates2))

    def test_sas7bdat_write_fractional_seconds(self):
        path = os.path.join(self.write_folder, "fractional_seconds.sas7bdat")
        pyreadstat.write_sas7bdat(self.df_sas_fractional_seconds, path)
        df, meta = pyreadstat.read_sas7bdat(path, output_format=self.backend)
        self.assertTrue(df.equals(self.df_sas_fractional_seconds))

    def test_sas7bdat_write_charnan(self):
        path = os.path.join(self.write_folder, "charnan.sas7bdat")
        pyreadstat.write_sas7bdat(self.df_charnan, path)
        df, meta = pyreadstat.read_sas7bdat(path, output_format=self.backend)
        df2 = nw.from_native(self.df_charnan)
        if self.backend != "pandas":
            new_ser = nw.new_series(name="object", values=[str(x) if x is not None else None for x in df2["object"]], dtype=nw.String, backend=self.backend)
            df2 = df2.with_columns(new_ser.alias("object"))
        df2 = df2.with_columns(nw.col("string", "object").fill_null(""))
        df2 = df2.with_columns(nw.col("integer").cast(nw.Float64))
        if self.backend == "pandas":
            df2 = df2.with_columns(nw.col("object").cast(nw.String))
        df2 = df2.to_native()
        self.assertTrue(df2.equals(df))

    def test_sas7bdat_write_user_missing(self):
        # bug in nw, nw.Object is not translated to pd.Object
        if self.backend == "pandas":
            df_orig = pd.DataFrame.from_dict({"Var1": [3.0, "A", "_", None], "Var2": ["a", "b", "c", "d"]})
        else:
            df_orig = nw.from_dict({"Var1": [3.0, "A", "_", None], "Var2": ["a", "b", "c", "d"]}, backend=self.backend,
                                   schema={"Var1": nw.Object, "Var2": nw.String}).to_native()
        missing_user_values = {'Var1': ['A', '_']}
        path = os.path.join(self.write_folder, "user_missing_write.sas7bdat")
        pyreadstat.write_sas7bdat(df_orig, path, missing_user_values=missing_user_values)

        df, meta = pyreadstat.read_sas7bdat(path, user_missing=True, output_format=self.backend)
        values = nw.from_native(df)["Var1"].to_list()
        self.assertListEqual(values[:3], [3.0, "A", "_"])
        self.assertTrue(values[3] is None or values[3] != values[3])
        self.assertDictEqual(meta.missing_user_values, missing_user_values)

        # without user_missing special missing values become missing
        df, meta = pyreadstat.read_sas7bdat(path, output_format=self.backend)
        self.assertEqual(nw.from_native(df)["Var1"].null_count(), 3)

    def test_sas7bdat_write_variable_formats(self):
        path = os.path.join(self.write_folder, "formats_write.sas7bdat")
        pyreadstat.write_sas7bdat(self.df_pandas, path, variable_format={'mynum': 'COMMA10.2', 'mydate': 'YYMMDD10'})
        df, meta = pyreadstat.read_sas7bdat(path, output_format=self.backend)
        self.assertEqual(meta.original_variable_types['mynum'], 'COMMA10.2')
        self.assertEqual(meta.original_variable_types['mydate'], 'YYMMDD10.')
        self.assertTrue(df.equals(self.df_pandas))

    def test_sas7bdat_write_errors(self):
        path = os.path.join(self.write_folder, "errors_write.sas7bdat")
        # SAS variable names are case insensitive
        df = nw.from_dict({"a": [1.0], "A": [2.0]}, backend=self.backend).to_native()
        with self.assertRaises(pyreadstat.ReadstatError):
            pyreadstat.write_sas7bdat(df, path)
        # SAS special missing values are uppercase
        df = pd.DataFrame({"a": [1.0, "a"]})
        with self.assertRaises(pyreadstat.PyreadstatError):
            pyreadstat.write_sas7bdat(df, path, missing_user_values={"a": ["a"]})

    def test_por_write_charnan(self):
        path = os.path.join(self.write_folder, "charnan_zsav.por")
        pyreadstat.write_por(self.df_charnan, path)
        df, meta = pyreadstat.read_por(path, output_format=self.backend)
        df.columns = [x.lower() for x in df.columns]
        df2 = nw.from_native(self.df_charnan)
        if self.backend != "pandas":
            new_ser = nw.new_series(name="object", values=[str(x) if x is not None else None for x in df2["object"]], dtype=nw.String, backend=self.backend)
            df2 = df2.with_columns(new_ser.alias("object"))
        df2 = df2.with_columns(nw.col("string", "object").fill_null(""))
        df2 = df2.with_columns(nw.col("integer").cast(nw.Float64))
        if self.backend == "pandas":
            df2 = df2.with_columns(nw.col("object").cast(nw.String))
        df2 = df2.to_native()
        self.assertTrue(df2.equals(df))

    def test_dta_write_charnan(self):
        path = os.path.join(self.write_folder, "charnan.dta")
        pyreadstat.write_dta(self.df_charnan, path)
        df, meta = pyreadstat.read_dta(path, output_format=self.backend)
        df2 = nw.from_native(self.df_charnan)
        if self.backend != "pandas":
            new_ser = nw.new_series(name="object", values=[str(x) if x is not None else None for x in df2["object"]], dtype=nw.String, backend=self.backend)
            df2 = df2.with_columns(new_ser.alias("object"))
        df2 = df2.with_columns(nw.col("string", "object").fill_null(""))
        df2 = df2.with_columns(nw.col("integer").cast(nw.Float64))
        if self.backend == "pandas":
            df2 = df2.with_columns(nw.col("object").cast(nw.String))
        df2 = df2.to_native()
        self.assertTrue(df2.equals(df))

    def test_set_value_labels(self):

        df, meta = pyreadstat.read_sav(os.path.join(self.basic_data_folder, "sample.sav"), output_format=self.backend)
        df_formatted = pyreadstat.set_value_labels(df, meta, formats_as_category=True)
        self.assertTrue(df_formatted.equals(self.df_pandas_formatted))
        # partial
        sub1_raw = df[['myord']]
        sub1 = pyreadstat.set_value_labels(sub1_raw, meta, formats_as_category=True)
        sub2 = self.df_pandas_formatted[['myord']]
        self.assertTrue(sub1.equals(sub2))
        
    def test_update_delete_file(self):
    
        df, meta = pyreadstat.read_sav(os.path.join(self.basic_data_folder, "sample.sav"), output_format=self.backend)
        dst_path = os.path.join(self.write_folder, "update_test.sav")
        pyreadstat.write_sav(df, dst_path, variable_value_labels = meta.variable_value_labels)
        # update
        meta.variable_value_labels.update({'mylabl':{1.0:"Gents", 2.0:"Ladies"}})
        pyreadstat.write_sav(df, dst_path, variable_value_labels = meta.variable_value_labels)
        df2, meta2 = pyreadstat.read_sav(dst_path, output_format=self.backend)
        self.assertDictEqual(meta2.variable_value_labels, meta.variable_value_labels)
        os.remove(dst_path)

    def test_xport_write_dates2_v8(self):
        # this sas7bdat file has features that are not compatible with v5
        df, meta = pyreadstat.read_sas7bdat(os.path.join(self.basic_data_folder, "dates_xpt.sas7bdat"), output_format=self.backend)
        dst_path = os.path.join(self.write_folder, "dates_xptv8.xpt")
        pyreadstat.write_xport(df, dst_path, file_format_version=8)
        df2, meta2 = pyreadstat.read_xport(dst_path, output_format=self.backend)
        self.assertTrue(df.equals(df2))

    def test_xport_dates2_v8(self):
        # this sas7bdat file has features that are not compatible with v5
        df, meta = pyreadstat.read_sas7bdat(os.path.join(self.basic_data_folder, "dates_xpt.sas7bdat"), output_format=self.backend)
        # this xpt file was written in SAS from the sas7bdat file
        df2, meta2 = pyreadstat.read_xport(os.path.join(self.basic_data_folder, "dates_xpt_v8.xpt"), output_format=self.backend)
        self.assertTrue(df.equals(df2))
        self.assertListEqual(meta.column_labels, meta2.column_labels)

    def test_sav_international_utf8_char_value(self):
        # a file that has a value with international characters and the file is coded in utf-8
        df, meta = pyreadstat.read_sav(os.path.join(self.basic_data_folder, "tegulu.sav"), output_format=self.backend)
        self.assertTrue(nw.from_native(df)[0,1] == "నేను గతంలో వాడిన బ")

    def test_sav_international_varname(self):
        # a file with a varname with international characters
        df, meta = pyreadstat.read_sav(os.path.join(self.basic_data_folder, "hebrews.sav"), output_format=self.backend)
        self.assertTrue(df.columns[0] == "ותק_ב")

    def test_sav_original_var_types(self):
        # a file with a varname with international characters
        df, meta = pyreadstat.read_sav(os.path.join(self.basic_data_folder, "test_width.sav"), output_format=self.backend)
        self.assertEqual(meta.original_variable_types['StartDate'],'A1024')
        self.assertEqual(meta.original_variable_types['ResponseId'],'A18')
        self.assertEqual(meta.original_variable_types['Duration__in_seconds_'],'F40.2')
        self.assertEqual(meta.original_variable_types['Finished'],'F1.0')
        self.assertEqual(meta.readstat_variable_types['Finished'],'double')

    def test_sav_write_longstr(self):
        path = os.path.join(self.write_folder, "longstr.sav")
        pyreadstat.write_sav(self.df_longstr, path, variable_display_width={"v1": 1000})
        df, meta = pyreadstat.read_sav(path, output_format=self.backend)
        self.assertTrue(meta.variable_display_width['v1']==1000)
        self.assertTrue(len(nw.from_native(df)[0,0])==2345)

    def test_dta_write_longstr(self):
        path = os.path.join(self.write_folder, "longstr.dta")
        df_longstr = self.df_longstr
        pyreadstat.write_dta(self.df_longstr, path)
        df, meta = pyreadstat.read_dta(path, output_format=self.backend)
        self.assertTrue(df.equals(df_longstr))
        
        
    def test_sas7bdat_file_label_linux(self):
        "testing file label for file produced on linux"
        path = os.path.join(self.basic_data_folder, "test_file_label_linux.sas7bdat")
        df, meta = pyreadstat.read_sas7bdat(path, output_format=self.backend)
        self.assertEqual(meta.file_label, "mytest label")
        self.assertEqual(meta.table_name, "TEST_DATA")

    def test_sas7bdat_extra_date_formats(self):
        "testing extra date format argument"
        path = os.path.join(self.basic_data_folder, "date_test.sas7bdat")
        df, meta = pyreadstat.read_sas7bdat(path, extra_date_formats=["MMYY", "YEAR"], output_format=self.backend)
        self.assertEqual(nw.from_native(df)['yr'][0], date(2023,1,1))
        self.assertEqual(nw.from_native(df)['dtc4'][0], date(2023,7,1))

    def test_sas7bdat_file_label_windows(self):
        "testing file label for file produced on windows"
        path = os.path.join(self.basic_data_folder, "test_file_label_win.sas7bdat")
        df, meta = pyreadstat.read_sas7bdat(path, output_format=self.backend)
        self.assertEqual(meta.file_label, "mytest label")
        self.assertEqual(meta.table_name, "TEST_DATA")

    def test_sav_write_variable_formats(self):
        "testing variable formats for SAV files"
        path = os.path.join(self.write_folder, "variable_format.sav")
        df = nw.from_dict({'restricted':[1023, 10], 'integer':[1,2]}, backend=self.backend)
        formats = {'restricted':'restricted_integer', 'integer':'integer'}
        pyreadstat.write_sav(df, path, variable_format=formats)
        df2, meta2 = pyreadstat.read_sav(path, output_format=self.backend)
        self.assertEqual(meta2.original_variable_types['restricted'], "N4")
        self.assertEqual(meta2.original_variable_types['integer'], "F1.0")

    def test_sav_ordered_categories(self):
        path = os.path.join(self.basic_data_folder, "ordered_category.sav")
        df, meta = pyreadstat.read_sav(path, apply_value_formats=True, formats_as_ordered_category=True, output_format=self.backend)
        if self.backend == "pandas":
            self.assertTrue(df["Col1"].cat.ordered)
            categories = df["Col1"].cat.categories.to_list()
        else:
            # in polars it is enum, it is ordered by default
            self.assertTrue(type(nw.from_native(df)["Col1"].dtype) == nw.Enum)
            categories = nw.from_native(df)["Col1"].dtype.categories
        self.assertListEqual(list(categories), ['high', 'low', 'medium'])

    def test_sav_ordered_categories_repeated_label_at_zero(self):
        path = os.path.join(self.write_folder, "repeated_label.sav")
        data = pd.DataFrame({"code": [1, 2, 0]})
        labels = {"code": {2: "low", 1: "high", 0: "low"}}
        pyreadstat.write_sav(data, path, variable_value_labels=labels)
        df, _ = pyreadstat.read_sav(
            path, apply_value_formats=True, formats_as_ordered_category=True, output_format=self.backend
        )
        if self.backend == "pandas":
            categories = df["code"].cat.categories
        else:
            categories = nw.from_native(df)["code"].dtype.categories
        self.assertEqual(list(categories), ["low", "high"])
        self.assertEqual(df["code"].to_list(), ["high", "low", "low"])

    def test_sav_ordered_categories_missing_values(self):
        path = os.path.join(self.write_folder, "ordered_missing.sav")
        data = pd.DataFrame({"code": [2, None, 1, 3], "text": ["b", None, "a", "c"]})
        labels = {"code": {1: "low", 2: "high"}}
        pyreadstat.write_sav(data[:3], path, variable_value_labels=labels)
        df, _ = pyreadstat.read_sav(
            path, apply_value_formats=True, formats_as_ordered_category=True, output_format=self.backend
        )
        if self.backend == "pandas":
            self.assertTrue(df["code"].cat.ordered)
            categories = df["code"].cat.categories
        else:
            categories = nw.from_native(df)["code"].dtype.categories
        self.assertEqual(list(categories), ["low", "high"])
        code = nw.from_native(df)["code"]
        self.assertEqual(code.is_null().to_list(), [False, True, False])
        self.assertEqual(code.drop_nulls().to_list(), ["high", "low"])

    def test_dta_ordered_categories_user_missing(self):
        path = os.path.join(self.write_folder, "ordered_user_missing.dta")
        data = pd.DataFrame({"code": [2, "a", 1, 3]})
        labels = {"code": {"a": "refused", 1: "low", 2: "high"}}
        pyreadstat.write_dta(data, path, variable_value_labels=labels, missing_user_values={"code": ["a"]})
        with warnings.catch_warnings():
            # polars cannot have a category with numbers and strings and warns about it
            warnings.simplefilter("ignore")
            df, _ = pyreadstat.read_dta(
                path,
                user_missing=True,
                apply_value_formats=True,
                formats_as_ordered_category=True,
                output_format=self.backend,
            )
        self.assertEqual(df["code"].to_list(), ["high", "refused", "low", 3])
        if self.backend == "pandas":
            self.assertEqual(df["code"].cat.categories.to_list(), ["low", "high", 3, "refused"])

    def test_sav_pathlib(self):
        if is_pathlib_available:
            path = Path(self.basic_data_folder).joinpath("sample.sav")
            df, meta = pyreadstat.read_sav(path, output_format=self.backend)
            self.assertTrue(df.equals(self.df_pandas))

    def test_sav_write_pathlib(self):
        if is_pathlib_available:
            file_label = "basic write"
            file_note = "These are some notes"
            col_labels = ["mychar label","mynum label", "mydate label", "dtime label", None, "myord label", "mytime label"]
            variable_value_labels = {'mylabl': {1.0: 'Male', 2.0: 'Female'}, 'myord': {1.0: 'low', 2.0: 'medium', 3.0: 'high'}}
            missing_ranges = {'mychar':['a'], 'myord': [{'hi':2, 'lo':1}]}
            #variable_alignment = {'mychar':"center", 'myord':"right"}
            variable_display_width = {'mychar':20}
            variable_measure = {"mychar": "nominal"}
            path = Path(self.write_folder).joinpath('pathlib_write.sav')
            pyreadstat.write_sav(self.df_pandas, path, file_label=file_label, column_labels=col_labels, note=file_note, 
                variable_value_labels=variable_value_labels, missing_ranges=missing_ranges, variable_display_width=variable_display_width,
                variable_measure=variable_measure) #, variable_alignment=variable_alignment)
            df, meta = pyreadstat.read_sav(path, user_missing=True, output_format=self.backend)
            self.assertTrue(df.equals(self.df_pandas))
            self.assertEqual(meta.file_label, file_label)
            self.assertListEqual(meta.column_labels, col_labels)
            self.assertEqual(meta.notes[0], file_note)
            self.assertDictEqual(meta.variable_value_labels, variable_value_labels)
            self.assertEqual(meta.variable_display_width['mychar'], variable_display_width['mychar'])
            #self.assertDictEqual(meta.variable_alignment, variable_alignment)
            self.assertEqual(meta.variable_measure["mychar"], variable_measure["mychar"])

    def test_sav_write_dictlabels(self):
        col_names = ["mychar", "mynum", "mydate", "dtime", "mylabl", "myord", "mytime"]
        col_labels = ["mychar label","mynum label", "mydate label", "dtime label", None, "myord label", "mytime label"]
        col_lab_dict = {k:v for k,v in zip(col_names, col_labels) if v}
        variable_value_labels = {'mylabl': {1.0: 'Male', 2.0: 'Female'}, 'myord': {1.0: 'low', 2.0: 'medium', 3.0: 'high'}}
        missing_ranges = {'mychar':['a'], 'myord': [{'hi':2, 'lo':1}]}
        path = os.path.join(self.write_folder, "dictlabel_write.sav")
        pyreadstat.write_sav(self.df_pandas, path, column_labels=col_lab_dict)
        df, meta = pyreadstat.read_sav(path, user_missing=True, output_format=self.backend)
        self.assertTrue(df.equals(self.df_pandas))
        self.assertListEqual(meta.column_labels, col_labels)
    
    def test_dta_write_single_value_user_missing(self):
        df = nw.from_dict({"var": ["a", "a", "a", "a"]}, backend=self.backend).to_native()
        missing_user_values = {"var": ["a"]}
        path = os.path.join(self.write_folder, "singleusermissing.dta")
        pyreadstat.write_dta(df=df, dst_path=path, missing_user_values=missing_user_values,version=12) 
        df2, meta2 = pyreadstat.read_dta(path, user_missing=True, output_format=self.backend)
        self.assertTrue(df.equals(df2))

    def test_dta_write_only_missing_and_user_missing(self):
        if self.backend=="pandas":
            temp = np.nan
        else:
            temp = None
        df = nw.from_dict({"var": [temp, "a", "b"]}, backend=self.backend).to_native()
        path = os.path.join(self.write_folder, "onlymissing_and_usermissing.dta")
        variable_value_labels={"var": {1: "Val 1", 2: "Val 2", 3: "Val 3", "a": "Missing A", "b": "Missing B", } }
        missing_user_values={"var": ["a", "b"]}
        pyreadstat.write_dta(df, path, variable_value_labels=variable_value_labels, missing_user_values=missing_user_values,version=12)
        df2, meta2 = pyreadstat.read_dta(path, user_missing=True, output_format=self.backend)
        self.assertTrue(df.equals(df2))

    def test_sav_outputformat_dict(self):
        df, meta = pyreadstat.read_sav(os.path.join(self.basic_data_folder, "sample.sav"), output_format='dict')
        self.assertTrue(meta.number_columns == len(self.df_pandas.columns))
        self.assertTrue(meta.number_rows == len(self.df_pandas))
        self.assertTrue(len(meta.notes)>0)
        self.assertTrue(meta.variable_display_width["mychar"]==9)
        self.assertTrue(meta.variable_storage_width["mychar"] == 1)
        self.assertTrue(meta.variable_measure["mychar"]=="nominal")
        self.assertTrue(meta.readstat_variable_types["mychar"]=="string")
        self.assertTrue(meta.readstat_variable_types["myord"]=="double")
        kwds = {}
        if self.backend == "pandas":
            kwds['orient'] = 'list'
        padic = self.df_pandas.to_dict(**kwds)
        for colname, data in df.items():
            curdfcol = df[colname]
            for indx, val in enumerate(data):
                if pd.isna(val) and pd.isna(curdfcol[indx]):
                    continue
                self.assertTrue(val==curdfcol[indx])

    def test_sav_write_rowcompression(self):
        file_label = "row compression write"
        file_note = "These are some notes"
        col_labels = ["mychar label","mynum label", "mydate label", "dtime label", None, "myord label", "mytime label"]
        variable_value_labels = {'mylabl': {1.0: 'Male', 2.0: 'Female'}, 'myord': {1.0: 'low', 2.0: 'medium', 3.0: 'high'}}
        missing_ranges = {'mychar':['a'], 'myord': [{'hi':2, 'lo':1}]}
        #variable_alignment = {'mychar':"center", 'myord':"right"}
        variable_display_width = {'mychar':20}
        variable_measure = {"mychar": "nominal"}
        path = os.path.join(self.write_folder, "rowcompression_write.sav")
        pyreadstat.write_sav(self.df_pandas, path, file_label=file_label, column_labels=col_labels, note=file_note, 
            variable_value_labels=variable_value_labels, missing_ranges=missing_ranges, variable_display_width=variable_display_width,
            variable_measure=variable_measure, row_compress=True) #, variable_alignment=variable_alignment)
        df, meta = pyreadstat.read_sav(path, user_missing=True, output_format=self.backend)
        self.assertTrue(df.equals(self.df_pandas))
        self.assertEqual(meta.file_label, file_label)
        self.assertListEqual(meta.column_labels, col_labels)
        self.assertEqual(meta.notes[0], file_note)
        self.assertDictEqual(meta.variable_value_labels, variable_value_labels)
        self.assertEqual(meta.variable_display_width['mychar'], variable_display_width['mychar'])
        #self.assertDictEqual(meta.variable_alignment, variable_alignment)
        self.assertEqual(meta.variable_measure["mychar"], variable_measure["mychar"])

    def test_dta_write_int_missing(self):
        if self.backend == "pandas":
            df = pd.DataFrame.from_dict({'a': [ 1, 2, None]},dtype='Int32')
        else:
            df = nw.from_dict({'a': [ 1, 2, None]}, backend=self.backend, schema={'a': nw.Int32}).to_native()
        path = os.path.join(self.write_folder, "missingint.dta")
        pyreadstat.write_dta(df, path)
        df2, meta2 = pyreadstat.read_dta(path, output_format=self.backend)
        if self.backend == "pandas":
            df2["a"] = df2["a"].astype('Int32')
        self.assertTrue(df.equals(df2))

    def test_dta_write_bool_missing(self):
        if self.backend == "pandas":
            df = pd.DataFrame.from_dict({'a': [ True, False, None]},dtype='boolean')
        else:
            df = nw.from_dict({'a': [ True, False, None]}, backend=self.backend, schema={'a': nw.Boolean}).to_native()
        path = os.path.join(self.write_folder, "missingbool.dta")
        pyreadstat.write_dta(df, path)
        df2, meta2 = pyreadstat.read_dta(path, output_format=self.backend)
        if self.backend == "pandas":
            df2["a"] = df2["a"].astype('boolean')
        else:
            df2 = nw.from_native(df2).with_columns(nw.col("a").cast(nw.Boolean)).to_native()
        self.assertTrue(df.equals(df2))

    def test_sav_write_formatted(self):
        path = os.path.join(self.write_folder, "formatted.sav")
        pyreadstat.write_sav(self.df_pandas_formatted, path)
        df, meta = pyreadstat.read_sav(path,  output_format=self.backend)
        df2 = nw.from_native(self.df_pandas_formatted)
        df2 = df2.with_columns(nw.col("myord", "mylabl").cast(nw.String)).to_native()
        self.assertTrue(df.equals(df2))

    def test_sav_write_formatted_nulls(self):
        """
        apply format when some columns have some nulls or all nulls
        all nulls raises a warning in polars
        """
        labels = {'a': {1:'a', 2: 'b'}, 'b': {1:'c'}, 'c': {1:'d'}}
        data = {'a': [1,2,3], 'b':[1, 1, None], 'c': [None, None, None]}
        df = nw.from_dict(data, schema={'a':nw.Float64, 'b':nw.Float64, 'c': nw.Float64}, backend=self.backend).to_native()
        path = os.path.join(self.write_folder, "formatted_nulls.sav")
        pyreadstat.write_sav(df, path, variable_value_labels=labels) 
        schema = dict()
        null = np.nan
        if self.backend != "pandas":
            schema={'a':nw.String, 'b':nw.Categorical, 'c': None}
            null = None
        data_result = {'a': ['a','b', '3.0'], 'b':['c', 'c', null], 'c': [null, null, null]}
        df_control = nw.from_dict(data_result, schema=schema, backend=self.backend).to_native()
        df2, meta2 = pyreadstat.read_sav(path, apply_value_formats=True, output_format=self.backend)
        new_ser = nw.new_series(name="a", values=[str(x) for x in df2["a"]], dtype=nw.String, backend=self.backend)
        df2 = nw.from_native(df2).with_columns(new_ser.alias("a")).to_native()
        cat_type = object
        if is_pandas_version_newer_than_2:
            cat_type = str
        if self.backend == "pandas":
            df_control = nw.from_native(df_control).with_columns(nw.col('b').cast(nw.Categorical)).to_native()
            df_control['c'] = df_control['c'].astype(cat_type).astype("category")
        self.assertTrue(df2.equals(df_control))

    def test_sav_write_mixed_types(self):
        csv_path = os.path.join(self.basic_data_folder, "mixed_types.csv")
        kwds = {}
        if backend == "polars":
            kwds["try_parse_dates"] = True
        df_ori = nw.read_csv(csv_path, backend=self.backend, **kwds)
        df = df_ori.clone()
        time_unit = "ns"
        if is_pandas_version_newer_than_2:
            time_unit = "us"
        if self.backend != "pandas":
            # convince polars to take columns with mixed types
            temp = [0 if x=="0" else x for x in df["col_other"]]
            newser = nw.new_series(name="col_other", values=temp , dtype=nw.Object, backend=df.implementation) 
            df = df.with_columns(newser.alias("col_other"))
            temp = [datetime.strptime('2814-01-01 00:00:00', '%Y-%m-%d %H:%M:%S') if x.startswith('2814') else x for x in df["total_time"]]
            newser = nw.new_series(name="total_time", values=temp, dtype=nw.Object, backend=df.implementation) 
            df = df.with_columns(newser.alias("total_time"))
        else:
            df = df.with_columns(nw.when(nw.col("col_other")=='0').then(nw.lit(0)).otherwise(nw.col('col_other')).alias('col_other'))
            df = df.with_columns(nw.when(nw.col("total_time")=='2814-01-01 00:00:00')
                                   .then(nw.lit(datetime.strptime('2814-01-01 00:00:00', '%Y-%m-%d %H:%M:%S')))
                                   .otherwise(nw.col('total_time'))
                                   .alias('total_time'))
            df = df.with_columns(nw.col("datestamp").cast(nw.Datetime(time_unit=time_unit)))
            df_ori = df_ori.with_columns(nw.col("datestamp").cast(nw.Datetime(time_unit=time_unit)))
        df = df.to_native()
        path = os.path.join(self.write_folder, "mixed_types.sav")
        pyreadstat.write_sav(df, path)
        df2, meta = pyreadstat.read_sav(path,  output_format=self.backend)
        self.assertTrue(df_ori.to_native().equals(df2))

    def test_write_sav_locked_file(self):
        """Test that writing to a locked or unwritable file raises PyreadstatError, not a crash (issue #328)."""
        from pyreadstat._readstat_parser import PyreadstatError
        import stat

        df = nw.from_native(self.df_pandas).to_native()
        path = os.path.join(self.write_folder, "locked_write_test.sav")

        if os.name == "nt":
            import msvcrt
            pyreadstat.write_sav(df, path)
            f = open(path, "r+b")
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            try:
                with self.assertRaises(PyreadstatError):
                    pyreadstat.write_sav(df, path)
            finally:
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
                f.close()
                os.remove(path)
        else:
            pyreadstat.write_sav(df, path)
            os.chmod(path, stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)
            try:
                if os.getuid() != 0:
                    with self.assertRaises(PyreadstatError):
                        pyreadstat.write_sav(df, path)
            finally:
                os.chmod(path, stat.S_IRWXU)
                os.remove(path)

    def test_read_sav_file_handle(self):
        """Test reading SAV file from file-like object (e.g., zip archive)"""
        sav_file = os.path.join(self.basic_data_folder, "sample.sav")
        
        #with tempfile.NamedTemporaryFile(suffix=".zip", delete=True, dir=self.write_folder) as tmp:
        with tempfile.TemporaryDirectory() as tmp_dir:
            zip_file = os.path.join(tmp_dir, "sample.zip")
            with zipfile.ZipFile(zip_file, "w", zipfile.ZIP_DEFLATED) as zf:
                zf.write(sav_file, "sample.sav")
            
            #with zipfile.ZipFile(tmp.name, "r") as zf:
            with zipfile.ZipFile(zip_file, "r") as zf:
                with zf.open("sample.sav", "r") as fh:
                    df, meta = pyreadstat.read_sav(fh, output_format=self.backend)
                    
                    self.assertEqual(len(df.columns), len(self.df_pandas.columns))
                    self.assertEqual(len(df), len(self.df_pandas))
    def test_read_sav_bytesio_threads(self):
        """Test reading SAV file from file-like object in multiple threads at once (tests thread safety)"""

        class SlowBytesIO(io.BytesIO):
            """A BytesIO that sleeps a bit on each read. This subclass is necessary because we want
            to test paralell threads reading at the same time, but the test data is so small that
            the reads are too fast to overlap. """
            def read(self, *args, **kwargs):
                time.sleep(0.001)
                return super().read(*args, **kwargs)

        def read_sav_file(buffer):
            df, meta = pyreadstat.read_sav(buffer, output_format=self.backend)
            return df, meta

        sav_file = os.path.join(self.basic_data_folder, "sample.sav")
        with open(sav_file, "rb") as f:
            file_bytes = f.read()
        num_threads = 5
        buffers = [SlowBytesIO(file_bytes) for _ in range(num_threads)]
        with ThreadPoolExecutor(max_workers=num_threads) as executor:
            results = list(executor.map(read_sav_file, buffers))
        for df, meta in results:
            self.assertEqual(len(df.columns), len(self.df_pandas.columns))
            self.assertEqual(len(df), len(self.df_pandas))
            self.assertListEqual(list(df.columns), list(self.df_pandas.columns))

    def test_read_sav_bytesio(self):
        """Test reading SAV file from BytesIO (simulates remote/streaming data)"""
        sav_file = os.path.join(self.basic_data_folder, "sample.sav")
        
        with open(sav_file, "rb") as f:
            file_bytes = f.read()
        
        buffer = io.BytesIO(file_bytes)
        df, meta = pyreadstat.read_sav(buffer, output_format=self.backend)
        
        self.assertEqual(len(df.columns), len(self.df_pandas.columns))
        self.assertEqual(len(df), len(self.df_pandas))
        self.assertListEqual(list(df.columns), list(self.df_pandas.columns))

    def test_read_file_handle_short_and_oversized_reads(self):
        """read() of a file-like object may return fewer bytes than requested,
        and a misbehaving one may return more: neither may break the reader
        or write past the buffer."""
        files = [("sample.sav", pyreadstat.read_sav), ("sample.dta", pyreadstat.read_dta),
                 ("sample.sas7bdat", pyreadstat.read_sas7bdat), ("sample.xpt", pyreadstat.read_xport)]

        class ShortReads(io.RawIOBase):
            def __init__(self, content):
                self.buffer = io.BytesIO(content)
            def readable(self):
                return True
            def seekable(self):
                return True
            def seek(self, offset, whence=0):
                return self.buffer.seek(offset, whence)
            def tell(self):
                return self.buffer.tell()
            def read(self, size=-1):
                return self.buffer.read(min(size, 7) if size >= 0 else -1)

        class OversizedReads(io.BytesIO):
            def read(self, size=-1):
                return super().read(size) + b"\x00" * 100000

        for file_name, reader in files:
            path = os.path.join(self.basic_data_folder, file_name)
            with open(path, "rb") as fh:
                content = fh.read()
            expected, _ = reader(path, output_format=self.backend)
            df, _ = reader(ShortReads(content), output_format=self.backend)
            self.assertTrue(df.equals(expected), file_name)
            with self.assertRaises(pyreadstat.ReadstatError):
                reader(OversizedReads(content), output_format=self.backend)

    def test_sas7bdat_bytesio_chunk(self):
        sas7bdat_file = os.path.join(self.basic_data_folder, "sample.sas7bdat")

        with open(sas7bdat_file, "rb") as f:
            file_bytes = f.read()
        
        buffer = io.BytesIO(file_bytes)

        df, meta = pyreadstat.read_sas7bdat(buffer, row_limit = 2, row_offset =1, output_format=self.backend)
        df_pandas = nw.from_native(self.df_pandas)[1:3].to_native()
        if self.backend == "pandas":
            df_pandas = df_pandas.reset_index(drop=True)
            df_pandas["dtime"] = pd.to_datetime(df_pandas["dtime"])
        self.assertTrue(df.equals(df_pandas))
        self.assertTrue(meta.number_columns == len(self.df_pandas.columns))
        self.assertTrue(meta.number_rows == len(df_pandas))

    def test_multiprocess_reader_bytesio(self):
        fpath = os.path.join(self.basic_data_folder, "sample_large.sav")
        with open(fpath, "rb") as f:
            file_bytes = f.read()
        
        buffer = io.BytesIO(file_bytes)
        df_multi, meta_multi = pyreadstat.read_file_multiprocessing(pyreadstat.read_sav, buffer, output_format=self.backend) 
        df_single, meta_single = pyreadstat.read_sav(fpath, output_format=self.backend)
        self.assertTrue(df_multi.equals(df_single))
        self.assertEqual(meta_multi.number_rows, meta_single.number_rows)

    def test_sav_header_row_count_not_preallocated(self):
        """A tiny file announcing a huge number of rows must not make pyreadstat
        allocate memory for all of them before any row has been read."""
        import struct
        import tracemalloc
        df = pd.DataFrame({"a": [1.0], "b": ["x"]})
        path = os.path.join(self.write_folder, "huge_row_count.sav")
        pyreadstat.write_sav(df, path)
        with open(path, "rb") as fh:
            content = bytearray(fh.read())
        # the case count lives at offset 80 of the SPSS header
        self.assertEqual(struct.unpack("<i", content[80:84])[0], 1)
        content[80:84] = struct.pack("<i", 50_000_000)
        with open(path, "wb") as fh:
            fh.write(content)
        tracemalloc.start()
        try:
            with self.assertRaises(pyreadstat.ReadstatError):
                pyreadstat.read_sav(path, output_format=self.backend)
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        # preallocating 50 million rows for two columns takes about 800 MB
        self.assertLess(peak, 50 * 1024 * 1024)


if __name__ == '__main__':

    import sys

    if "--inplace" in sys.argv:
        script_folder = os.path.split(os.path.split(os.path.realpath(__file__))[0])[0]
        sys.path.insert(0, script_folder)
        sys.argv.remove('--inplace')

    backend = "pandas"
    for arg in sys.argv:
        if arg.startswith("--backend"):
            backend = arg.split("=")[1]
            sys.argv.remove(arg)
    # to avoid os.fork warnings when using polars
    #mp.set_start_method('forkserver') can also be 'spawn'
    # very slow, prefer to get the warning
    # TODO: document this in Readme:
    # DeprecationWarning: This process (pid=2314) is multi-threaded, use of fork() may lead to deadlocks in the child self.pid = os.fork()

    print(f"Using backend: {backend}")

    import pyreadstat

    print("package location:", pyreadstat.__file__)

    unittest.main()
