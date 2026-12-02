# =========================================================================== #
#            Copyright © His Majesty the King in right of Ontario,            #
#         as represented by the Minister of Natural Resources, 2026.          #
#                                                                             #
#                      © King's Printer for Ontario, 2026.                    #
#                                                                             #
#       Licensed under the Apache License, Version 2.0 (the 'License');       #
#          you may not use this file except in compliance with the            #
#                                  License.                                   #
#                  You may obtain a copy of the License at:                   #
#                                                                             #
#                  http://www.apache.org/licenses/LICENSE-2.0                 #
#                                                                             #
#    Unless required by applicable law or agreed to in writing, software      #
#     distributed under the License is distributed on an 'AS IS' BASIS,       #
#      WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or        #
#                                   implied.                                  #
#       See the License for the specific language governing permissions       #
#                       and limitations under the License.                    #
# =========================================================================== #

'''
Notebook display helpers for postobc execution results.

Formats summary tables, static comparison figures, and iframe-isolated
interactive SVG/HTML viewers with graceful fallback outside IPython.

Public APIs:
    - `build_iframe_html`: Wrap HTML content inside a sandboxed iframe.
    - `display_result`: Render RunResult artifacts in a notebook.
    - `summary_dataframe`: Convert RunResult into a pandas DataFrame.
'''

# standard imports
import html
import logging
import typing
# third-party imports
import pandas
# local imports
import postobc.runner as runner

LOGGER = logging.getLogger("postobc")


# ----- public functions
def summary_dataframe(result: runner.RunResult) -> pandas.DataFrame:
    '''
    Convert a pipeline ``RunResult`` into a summary ``DataFrame``.

    For ``sweep`` runs with trial summaries, returns one row per trial.
    For single runs, returns a one-row summary of outputs and metrics.

    Args:
        result:
            Completed pipeline execution result.

    Returns:
        pandas.DataFrame:
            Tabular summary of pipeline metrics and artifact paths.
    '''
    if result.sweep_report is not None:
        trial_summary = result.sweep_report.get("summary")
        if isinstance(trial_summary, list) and trial_summary:
            return pandas.DataFrame(trial_summary)

    return pandas.DataFrame([result.to_summary_dict()])


def build_iframe_html(html_content: str, height: int = 720) -> str:
    '''
    Wrap self-contained HTML inside an isolated ``<iframe>`` element.

    Isolates the dark-theme body styles of the interactive map viewer
    from JupyterLab and VS Code notebook stylesheets.

    Args:
        html_content:
            Full HTML document string to embed.
        height:
            Iframe height in pixels.

    Returns:
        str:
            HTML snippet containing the configured ``<iframe>`` tag.
    '''
    escaped = html.escape(html_content, quote=True)
    return (
        f'<iframe srcdoc="{escaped}" '
        f'style="width:100%; height:{height}px; '
        f'border:1px solid #334155; border-radius:10px;" '
        f'loading="lazy"></iframe>'
    )


def display_result(
    result: runner.RunResult,
    *,
    show_summary: bool = True,
    show_png: bool = True,
    show_html: bool = True,
    iframe_height: int = 720,
) -> None:
    '''
    Render execution summary, PNG graphic, and HTML viewer in notebooks.

    Falls back to logging artifact paths when ``IPython.display`` is
    unavailable in the active environment.

    Args:
        result:
            Completed ``RunResult`` returned by ``run_stage``.
        show_summary:
            Whether to display the summary DataFrame.
        show_png:
            Whether to display the comparison PNG image if generated.
        show_html:
            Whether to embed the interactive HTML map inside an iframe.
        iframe_height:
            Height in pixels for the embedded interactive viewer iframe.
    '''
    ipython_display = _try_import_ipython_display()
    if ipython_display is None:
        _log_fallback_summary(result)
        return

    if show_summary:
        ipython_display.display(summary_dataframe(result))

    if show_png and result.output_image and result.output_image.is_file():
        ipython_display.display(
            ipython_display.Image(filename=str(result.output_image))
        )

    if show_html and result.output_html and result.output_html.is_file():
        viewer_html = result.output_html.read_text(encoding="utf-8")
        iframe = build_iframe_html(viewer_html, height=iframe_height)
        ipython_display.display(ipython_display.HTML(iframe))


# ----- private helpers
def _try_import_ipython_display() -> typing.Any:
    '''Import IPython.display lazily, returning None when absent.'''
    try:
        import IPython.display as ipython_display
    except ImportError:
        return None
    return ipython_display


def _log_fallback_summary(result: runner.RunResult) -> None:
    '''Log summary information when IPython display is unavailable.'''
    summary = result.to_summary_dict()
    LOGGER.info("IPython unavailable; summary=%s", summary)
