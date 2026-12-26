"""Shared display settings for the demo launchers."""
import os


def show_details():
    """Technical details are available when the tools launcher is selected."""
    return os.environ.get('TENDERAI_ADDITIONAL_TOOLS') == '1'
