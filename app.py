from dash import Dash, html, dcc, Input, Output
import requests, pandas as pd, plotly.express as px
import numpy as np, os

# --- datos ---
URL = "https://geoquito.quito.gob.ec/server/rest/services/web_layer/plan_de_uso_gestion_del_suelo_ordenanza_2024_003/FeatureServer/2/query"
params = {
    "where": "nam IS NOT NULL AND superf_ha IS NOT NULL",
    "outFields": "nam,superf_ha,map,ror,rom,own",
    "returnGeometry": "false",
    "f": "json", "resultRecordCount": 20000
}
features = requests.get(URL, params=params).json().get("features", [])
df = pd.DataFrame([f["attributes"] for f in features])

def first_nonnull(s):
    for v in s:
        if pd.notna(v) and str(v).strip() != "":
            return v
    return None

agg = (df.groupby("nam", as_index=False)
         .agg(superf_ha=("superf_ha","sum"),
              map=("map", first_nonnull),
              ror=("ror", first_nonnull),
              rom=("rom", first_nonnull),
              own=("own", first_nonnull))
         .reset_index(drop=True))

# paleta fija por categoría (como acordamos)
agg_colors = agg.sort_values("superf_ha", ascending=True).reset_index(drop=True)
greens = px.colors.sequential.Greens[-len(agg_colors):]
color_map = {nam: col for nam, col in zip(agg_colors["nam"], greens)}

agg = agg.sort_values("superf_ha", ascending=False).reset_index(drop=True)
name_options = [{"label": n, "value": n} for n in agg["nam"]]

app = Dash(__name__)
app.title = "Áreas protegidas — Explorador interactivo"

COLOR_BORDER_SEL = "rgba(0,0,0,0.45)"
OPACITY_SEL = 1.0
OPACITY_OTH = 0.65

app.layout = html.Div([
    html.Div([
        html.H2("Sistema Nacional de Áreas Protegidas (SNAP)",
                style={"margin":"0","color":"#155D27","textAlign":"center","fontWeight":"800"}),
        html.Div("Superficie Total (ha)",
                 style={"textAlign":"center","marginTop":"2px","color":"#2E7D32","fontSize":"18px"})
    ], style={"marginBottom":"6px"}),

    html.Div([
        html.Div([
            html.Label("Selecciona un área protegida:", style={"fontWeight":"600"}),
            dcc.Dropdown(id="sel_area", options=name_options, placeholder="Escribe y selecciona un área…",
                         multi=False, style={"width":"100%"})
        ], style={"flex":"1"})
    ], style={"display":"flex","gap":"12px","margin":"8px 0 10px"}),

    html.Div([
        html.Div([ dcc.Graph(id="fig", style={"height":"700px"}) ], style={"flex":"7","minWidth":0}),
        html.Div(id="info_panel", style={
            "flex":"3","marginLeft":"14px","background":"white","border":"1px solid rgba(0,0,0,0.08)",
            "borderRadius":"12px","boxShadow":"0 6px 18px rgba(0,0,0,0.06)","padding":"14px",
            "alignSelf":"flex-start","maxHeight":"220px","minHeight":"140px","overflow":"hidden"
        })
    ], style={"display":"flex"})
], style={"maxWidth":"1200px","margin":"0 auto","fontFamily":"Arial, sans-serif"})

@app.callback(
    Output("fig","figure"),
    Output("info_panel","children"),
    Input("sel_area","value")
)
def update(selected_name):
    dff = agg.copy()
    dff_plot = dff.sort_values("superf_ha", ascending=True).reset_index(drop=True)

    base_colors = [color_map[n] for n in dff_plot["nam"]]
    if selected_name:
        opacities = [OPACITY_SEL if n==selected_name else OPACITY_OTH for n in dff_plot["nam"]]
        line_colors = [COLOR_BORDER_SEL if n==selected_name else "rgba(0,0,0,0.25)" for n in dff_plot["nam"]]
        line_widths = [1.6 if n==selected_name else 0.8 for n in dff_plot["nam"]]
    else:
        opacities = [OPACITY_SEL]*len(dff_plot)
        line_colors = ["rgba(0,0,0,0.25)"]*len(dff_plot)
        line_widths = [0.8]*len(dff_plot)

    fig = px.bar(dff_plot, x="superf_ha", y="nam",
                 labels={"nam":"Área protegida (nam)","superf_ha":"Área (ha)"}, orientation="h")
    fig.update_traces(
        marker_color=base_colors, marker_line_color=line_colors, marker_line_width=line_widths,
        text=[f"{v:.1f} ha" for v in dff_plot["superf_ha"]],
        textposition="outside", textfont=dict(color="#155D27", size=11),
        hovertemplate="<b>%{y}</b><br>Área: %{x:,.2f} ha<extra></extra>"
    )
    fig.data[0].marker.update(opacity=opacities)

    fig.update_layout(margin=dict(l=10,r=10,t=10,b=10), height=700, showlegend=False,
                      plot_bgcolor="white", transition=dict(duration=500, easing="cubic-in-out"))
    fig.update_xaxes(title_text="Superficie (hectáreas)", gridcolor="rgba(0,0,0,0.08)",
                     showline=True, linewidth=1, linecolor="rgba(0,0,0,0.4)")
    fig.update_yaxes(title_text="Nombre del área protegida", autorange="reversed",
                     gridcolor="rgba(0,0,0,0.05)", showline=True, linewidth=1, linecolor="rgba(0,0,0,0.4)")

    if selected_name:
        sel = dff.loc[dff["nam"]==selected_name].iloc[0]
        values = [sel.get("map"), sel.get("ror"), sel.get("rom"), sel.get("own")]
        values = [str(v) for v in values if pd.notna(v) and str(v).strip()!=""]
        if not values: values = ["(sin información disponible)"]
        card = html.Div([
            html.Div(selected_name, style={"fontWeight":"800","color":"#155D27","marginBottom":"8px","textAlign":"center"}),
            html.Div([html.Div(v, style={
                        "padding":"6px 10px","background":"rgba(46,125,50,0.06)",
                        "borderRadius":"8px","marginBottom":"6px","textAlign":"center"
                      }) for v in values])
        ])
    else:
        card = html.Div([
            html.Div("Selecciona un área para ver sus datos",
                     style={"textAlign":"center","color":"rgba(0,0,0,0.65)"})
        ])
    return fig, card

# WSGI para gunicorn (Render la usará)
server = app.server

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
