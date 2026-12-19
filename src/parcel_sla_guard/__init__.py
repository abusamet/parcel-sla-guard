# SPDX-License-Identifier: MIT
"""Parcel SLA Guard — offline courier parcel aging and SLA breach detection."""
from .core import Parcel, ParcelResult, SlaConfig, analyze_parcels, analyze_csv, normalize_status, render_report
__all__=["Parcel","ParcelResult","SlaConfig","analyze_parcels","analyze_csv","normalize_status","render_report"]
__version__="0.1.0"
