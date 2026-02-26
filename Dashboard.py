# dashboard_paris_2025.py
import streamlit as st
import pandas as pd
import plotly.express as px
import numpy as np
import requests
import io
import gzip
from datetime import datetime

# Configuration de la page
st.set_page_config(
    page_title="Dashboard Immobilier Paris 2025",
    page_icon="🏛️",
    layout="wide"
)

# --- Dictionnaire des arrondissements de Paris ---
# (Code INSEE -> Nom)
ARRONDISSEMENTS_PARIS = {
    "75101": "Paris 1er",
    "75102": "Paris 2ème",
    "75103": "Paris 3ème",
    "75104": "Paris 4ème",
    "75105": "Paris 5ème",
    "75106": "Paris 6ème",
    "75107": "Paris 7ème",
    "75108": "Paris 8ème",
    "75109": "Paris 9ème",
    "75110": "Paris 10ème",
    "75111": "Paris 11ème",
    "75112": "Paris 12ème",
    "75113": "Paris 13ème",
    "75114": "Paris 14ème",
    "75115": "Paris 15ème",
    "75116": "Paris 16ème",
    "75117": "Paris 17ème",
    "75118": "Paris 18ème",
    "75119": "Paris 19ème",
    "75120": "Paris 20ème"
}

# Inverser le dictionnaire pour avoir Nom -> Code INSEE
NOMS_ARRONDISSEMENTS_PARIS = {v: k for k, v in ARRONDISSEMENTS_PARIS.items()}

# --- Fonction de chargement des données 2025 pour Paris ---
@st.cache_data(ttl=3600)
def load_paris_2025_data():
    """
    Charge les données DVF 2025 pour tous les arrondissements de Paris
    depuis le fichier départemental compressé
    """
    url = "https://files.data.gouv.fr/geo-dvf/latest/csv/2025/departements/75.csv.gz"
    
    try:
        with st.spinner("📥 Téléchargement des données DVF 2025 pour Paris..."):
            response = requests.get(url, stream=True)
            response.raise_for_status()
        
        with st.spinner("🔄 Traitement des données..."):
            with gzip.open(io.BytesIO(response.content), 'rt', encoding='utf-8') as f:
                df = pd.read_csv(f, sep=',', low_memory=False)
        
        if df.empty:
            st.warning("Aucune donnée trouvée pour Paris en 2025")
            return pd.DataFrame()
        
        st.sidebar.success(f"✅ {len(df):,} transactions brutes chargées")
        return df
        
    except requests.exceptions.HTTPError as e:
        if response.status_code == 404:
            st.error("🚫 Les données 2025 ne sont pas encore disponibles pour Paris")
            st.info("📅 Les données DVF sont généralement publiées avec 2-3 mois de décalage")
        else:
            st.error(f"Erreur HTTP : {e}")
        return pd.DataFrame()
    except Exception as e:
        st.error(f"Erreur lors du chargement : {e}")
        return pd.DataFrame()

# --- Fonction de nettoyage et préparation ---
def prepare_data(df):
    """
    Nettoie et prépare les données pour l'analyse
    Adapté pour Paris avec des seuils de prix appropriés au marché de la capitale
    """
    if df.empty:
        return pd.DataFrame()
    
    df_clean = df.copy()
    
    # Conversion des dates
    if 'date_mutation' in df_clean.columns:
        df_clean["date_mutation"] = pd.to_datetime(df_clean["date_mutation"], 
                                                   format='%Y-%m-%d', 
                                                   errors='coerce')
    
    # Conversion des valeurs numériques
    if 'valeur_fonciere' in df_clean.columns:
        df_clean["valeur_fonciere"] = pd.to_numeric(df_clean["valeur_fonciere"], 
                                                    errors='coerce')
    
    if 'surface_reelle_bati' in df_clean.columns:
        df_clean["surface_reelle_bati"] = pd.to_numeric(df_clean["surface_reelle_bati"], 
                                                       errors='coerce')
    
    # Filtrage sur les types de biens principaux
    if 'type_local' in df_clean.columns:
        df_clean = df_clean[df_clean["type_local"].isin(['Maison', 'Appartement'])]
    
    # Suppression des valeurs manquantes critiques
    critical_cols = [col for col in ['valeur_fonciere', 'surface_reelle_bati'] 
                    if col in df_clean.columns]
    if critical_cols:
        df_clean = df_clean.dropna(subset=critical_cols)
    
    # Filtrage des valeurs aberrantes pour Paris
    if 'valeur_fonciere' in df_clean.columns:
        df_clean = df_clean[df_clean['valeur_fonciere'] > 50000]    # Min 50k€ (studios)
        df_clean = df_clean[df_clean['valeur_fonciere'] < 20000000] # Max 20M€ (luxe)
    
    if 'surface_reelle_bati' in df_clean.columns:
        df_clean = df_clean[df_clean['surface_reelle_bati'] > 5]     # Min 5m² (chambres de bonne)
        df_clean = df_clean[df_clean['surface_reelle_bati'] < 500]   # Max 500m² (très grands appartements)
    
    # Calcul du prix au m²
    if 'valeur_fonciere' in df_clean.columns and 'surface_reelle_bati' in df_clean.columns:
        df_clean['prix_m2'] = df_clean['valeur_fonciere'] / df_clean['surface_reelle_bati']
        # Seuils adaptés au marché parisien
        df_clean = df_clean[(df_clean['prix_m2'] > 3000) & (df_clean['prix_m2'] < 50000)]
    
    # Ajout du nom d'arrondissement
    if 'code_commune' in df_clean.columns:
        df_clean['code_commune'] = df_clean['code_commune'].astype(str).str.zfill(5)
        df_clean['arrondissement'] = df_clean['code_commune'].map(ARRONDISSEMENTS_PARIS)
        # Conserver uniquement les arrondissements que nous avons dans notre dictionnaire
        df_clean = df_clean.dropna(subset=['arrondissement'])
    
    return df_clean

# --- Interface Utilisateur ---
st.title("🏛️ Dashboard Immobilier Paris - Données 2025")
st.markdown("*Source : data.gouv.fr / DVF*")
st.markdown("Département de Paris (75) - Tous les arrondissements")

# Chargement des données
df_brut = load_paris_2025_data()

if df_brut.empty:
    st.info("💡 Les données 2025 ne sont pas encore disponibles. Vous pouvez :")
    col1, col2 = st.columns(2)
    with col1:
        if st.button("📊 Utiliser les données 2024"):
            st.switch_page("dashboard_paris_2024.py")  # À créer
    with col2:
        if st.button("🔄 Vérifier à nouveau"):
            st.rerun()
    st.stop()

# Préparation des données
with st.spinner("🧹 Nettoyage et préparation des données..."):
    df = prepare_data(df_brut)

if df.empty:
    st.warning("⚠️ Aucune transaction valide après nettoyage des données")
    
    with st.expander("🔍 Voir les colonnes disponibles"):
        st.write("Colonnes dans le fichier source :")
        st.write(df_brut.columns.tolist())
        
        if 'code_commune' in df_brut.columns:
            st.write("Arrondissements présents dans les données brutes :")
            arrondissements_presents = df_brut['code_commune'].astype(str).str[:5].unique()
            st.write(sorted(arrondissements_presents)[:20])
    st.stop()

# --- Sélection de l'arrondissement ---
st.sidebar.header("📍 Sélection de l'arrondissement")
arrondissements_disponibles = sorted(df['arrondissement'].unique())

if not arrondissements_disponibles:
    st.error("Aucun arrondissement trouvé dans les données")
    st.stop()

# Option pour voir tous les arrondissements ou un seul
vue_globale = st.sidebar.checkbox("Voir tous les arrondissements", value=False)

if not vue_globale:
    selected_arrondissement_name = st.sidebar.selectbox(
        "Choisissez un arrondissement :",
        options=arrondissements_disponibles,
        index=arrondissements_disponibles.index("Paris 6ème") if "Paris 6ème" in arrondissements_disponibles else 0
    )
    df_filtre = df[df['arrondissement'] == selected_arrondissement_name].copy()
    titre_principal = selected_arrondissement_name
else:
    df_filtre = df.copy()
    titre_principal = "Tous les arrondissements de Paris"

if df_filtre.empty:
    st.warning(f"Aucune donnée pour {titre_principal} en 2025")
    st.stop()

# --- Filtres avancés ---
st.sidebar.header("🔧 Filtres")

# Filtre code postal
if 'code_postal' in df_filtre.columns:
    codes_postaux = sorted(df_filtre['code_postal'].astype(str).unique())
    code_postal_selection = st.sidebar.multiselect(
        "Code postal", 
        codes_postaux, 
        default=[]
    )
else:
    code_postal_selection = []

# Filtre type de bien
if 'type_local' in df_filtre.columns:
    type_local_options = ['Tous', 'Maison', 'Appartement']
    type_local = st.sidebar.selectbox("Type de bien", type_local_options)
else:
    type_local = 'Tous'

# Filtre prix avec valeurs dynamiques (adapté à Paris)
prix_min = st.sidebar.number_input(
    "Prix minimum (€)", 
    value=0, 
    step=50000,
    min_value=0
)
prix_max = st.sidebar.number_input(
    "Prix maximum (€)", 
    value=int(df_filtre['valeur_fonciere'].max()), 
    step=100000,
    min_value=0
)

# Filtre surface (adapté à Paris)
surface_min = st.sidebar.slider(
    "Surface minimum (m²)",
    min_value=0,
    max_value=int(df_filtre['surface_reelle_bati'].max()),
    value=0
)

# Filtre prix au m²
prix_m2_min, prix_m2_max = st.sidebar.slider(
    "Prix au m² (€/m²)",
    min_value=0,
    max_value=50000,
    value=(0, 50000),
    step=500
)

# Application des filtres
df_filtre_temp = df_filtre.copy()

if code_postal_selection and 'code_postal' in df_filtre_temp.columns:
    df_filtre_temp = df_filtre_temp[df_filtre_temp['code_postal'].astype(str).isin(code_postal_selection)]

df_filtre_temp = df_filtre_temp[
    (df_filtre_temp['valeur_fonciere'] >= prix_min) & 
    (df_filtre_temp['valeur_fonciere'] <= prix_max) &
    (df_filtre_temp['surface_reelle_bati'] >= surface_min) &
    (df_filtre_temp['prix_m2'] >= prix_m2_min) & 
    (df_filtre_temp['prix_m2'] <= prix_m2_max)
]

if type_local != 'Tous' and 'type_local' in df_filtre_temp.columns:
    df_filtre_temp = df_filtre_temp[df_filtre_temp['type_local'] == type_local]

df_filtre = df_filtre_temp

if df_filtre.empty:
    st.warning("Aucune transaction ne correspond à vos filtres.")
    st.stop()

# --- KPIs ---
st.header(f"📊 Indicateurs Clés - {titre_principal}")

col1, col2, col3, col4, col5 = st.columns(5)

with col1:
    prix_m2_moyen = df_filtre['prix_m2'].mean()
    st.metric(
        "Prix moyen / m²", 
        f"{prix_m2_moyen:,.0f} €"
    )

with col2:
    prix_median = df_filtre['valeur_fonciere'].median()
    st.metric("Prix médian", f"{prix_median:,.0f} €")

with col3:
    nb_transactions = len(df_filtre)
    st.metric("Transactions", f"{nb_transactions:,}")

with col4:
    surface_moyenne = df_filtre['surface_reelle_bati'].mean()
    st.metric("Surface moyenne", f"{surface_moyenne:.0f} m²")

with col5:
    if 'nombre_pieces_principales' in df_filtre.columns:
        pieces_moyennes = df_filtre['nombre_pieces_principales'].mean()
        st.metric("Pièces principales", f"{pieces_moyennes:.1f}")

# --- Visualisations ---
st.header(f"📈 Analyses - {titre_principal}")

# Si vue globale, ajouter un classement des arrondissements
if vue_globale:
    st.subheader("🏆 Classement des arrondissements par prix au m²")
    
    # Calculer les statistiques par arrondissement
    stats_arrond = df_filtre.groupby('arrondissement').agg({
        'prix_m2': ['mean', 'median', 'std'],
        'valeur_fonciere': 'count',
        'surface_reelle_bati': 'mean'
    }).round(0)
    
    stats_arrond.columns = ['Prix moyen/m²', 'Prix médian/m²', 'Écart-type', 'Nb transactions', 'Surface moyenne']
    stats_arrond = stats_arrond.sort_values('Prix moyen/m²', ascending=False).reset_index()
    
    # Formatage des colonnes
    stats_arrond['Prix moyen/m²'] = stats_arrond['Prix moyen/m²'].apply(lambda x: f"{x:,.0f} €")
    stats_arrond['Prix médian/m²'] = stats_arrond['Prix médian/m²'].apply(lambda x: f"{x:,.0f} €")
    stats_arrond['Surface moyenne'] = stats_arrond['Surface moyenne'].apply(lambda x: f"{x:.0f} m²")
    
    st.dataframe(stats_arrond, use_container_width=True, hide_index=True)
    
    # Graphique comparatif
    fig = px.bar(
        stats_arrond,
        x='arrondissement',
        y='Prix moyen/m²',
        title="Comparaison des prix au m² par arrondissement",
        color='Prix moyen/m²',
        color_continuous_scale='Viridis'
    )
    st.plotly_chart(fig, use_container_width=True)

col1, col2 = st.columns(2)

with col1:
    st.subheader("Distribution des prix au m²")
    fig = px.histogram(
        df_filtre, 
        x='prix_m2', 
        nbins=50,
        color='arrondissement' if vue_globale and len(df_filtre['arrondissement'].unique()) <= 10 else None,
        marginal="box",
        title=f"Prix au m² - {titre_principal}",
        labels={'prix_m2': 'Prix au m² (€)', 'count': 'Nombre de transactions'}
    )
    st.plotly_chart(fig, use_container_width=True)

with col2:
    st.subheader("Prix selon la surface")
    fig = px.scatter(
        df_filtre,
        x='surface_reelle_bati',
        y='valeur_fonciere',
        color='arrondissement' if vue_globale else 'type_local',
        hover_data=['code_postal'],
        title="Corrélation surface / prix",
        labels={
            'surface_reelle_bati': 'Surface (m²)',
            'valeur_fonciere': 'Prix (€)'
        }
    )
    st.plotly_chart(fig, use_container_width=True)

# --- Carte ---
st.subheader(f"🗺️ Carte des transactions - {titre_principal}")

if 'latitude' in df_filtre.columns and 'longitude' in df_filtre.columns:
    df_carte = df_filtre.dropna(subset=['latitude', 'longitude'])
    
    if not df_carte.empty:
        # Limiter à 1000 points pour la performance
        if len(df_carte) > 1000:
            df_carte = df_carte.sample(1000)
            st.caption(f"Affichage de 1000 transactions sur {len(df_filtre)} (échantillon aléatoire)")
        
        fig = px.scatter_mapbox(
            df_carte,
            lat="latitude",
            lon="longitude",
            color="prix_m2",
            size="surface_reelle_bati",
            hover_data={
                "valeur_fonciere": ":.0f",
                "type_local": True,
                "surface_reelle_bati": ":.0f",
                "prix_m2": ":.0f",
                "arrondissement": True
            },
            color_continuous_scale="RdYlGn_r",
            size_max=12,
            zoom=12,
            mapbox_style="open-street-map",
            title=f"Transactions à Paris"
        )
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("📍 Données de géolocalisation non disponibles")

# --- Évolution temporelle ---
st.subheader(f"📅 Évolution des transactions - {titre_principal}")

if 'date_mutation' in df_filtre.columns and not df_filtre.empty:
    df_filtre['mois'] = df_filtre['date_mutation'].dt.to_period('M')
    
    if vue_globale:
        df_mensuel = df_filtre.groupby(['mois', 'arrondissement']).agg({
            'prix_m2': 'mean',
            'valeur_fonciere': 'count'
        }).round(0).reset_index()
        df_mensuel['mois'] = df_mensuel['mois'].astype(str)
        
        fig = px.line(
            df_mensuel,
            x='mois',
            y='prix_m2',
            color='arrondissement',
            title="Évolution du prix au m² par arrondissement",
            markers=True
        )
        st.plotly_chart(fig, use_container_width=True)
    else:
        df_mensuel = df_filtre.groupby('mois').agg({
            'prix_m2': 'mean',
            'valeur_fonciere': ['count', 'mean']
        }).round(0)
        
        df_mensuel.columns = ['prix_m2_moyen', 'nb_transactions', 'prix_moyen']
        df_mensuel = df_mensuel.reset_index()
        df_mensuel['mois'] = df_mensuel['mois'].astype(str)
        
        col1, col2 = st.columns(2)
        
        with col1:
            fig = px.line(
                df_mensuel,
                x='mois',
                y='prix_m2_moyen',
                title="Évolution du prix au m²",
                markers=True
            )
            st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            fig = px.bar(
                df_mensuel,
                x='mois',
                y='nb_transactions',
                title="Nombre de transactions par mois"
            )
            st.plotly_chart(fig, use_container_width=True)

# --- Top des ventes et tableau ---
st.subheader("💰 Top 10 des ventes les plus élevées")
top_ventes = df_filtre.nlargest(10, 'valeur_fonciere')[
    ['date_mutation', 'valeur_fonciere', 'surface_reelle_bati', 'prix_m2', 'type_local', 'arrondissement', 'code_postal']
]
if not top_ventes.empty:
    top_ventes['valeur_fonciere'] = top_ventes['valeur_fonciere'].apply(lambda x: f"{x:,.0f} €")
    top_ventes['prix_m2'] = top_ventes['prix_m2'].apply(lambda x: f"{x:,.0f} €/m²")
    st.dataframe(top_ventes, use_container_width=True, hide_index=True)

# --- Analyse par tranches de prix ---
st.subheader("📊 Répartition par tranches de prix")
bins = [0, 300000, 500000, 750000, 1000000, 1500000, 2000000, 5000000, float('inf')]
labels = ['<300k', '300-500k', '500-750k', '750k-1M', '1-1.5M', '1.5-2M', '2-5M', '>5M']
df_filtre['tranche_prix'] = pd.cut(df_filtre['valeur_fonciere'], bins=bins, labels=labels)

fig = px.pie(
    df_filtre,
    names='tranche_prix',
    title="Répartition des transactions par tranche de prix",
    hole=0.4
)
st.plotly_chart(fig, use_container_width=True)

# --- Dernières transactions ---
st.subheader("📋 Dernières transactions")
df_display = df_filtre.sort_values('date_mutation', ascending=False).head(50)

display_cols = ['date_mutation', 'valeur_fonciere', 'surface_reelle_bati', 
                'prix_m2', 'type_local', 'arrondissement', 'code_postal']
available_cols = [col for col in display_cols if col in df_display.columns]

if available_cols:
    for col in ['valeur_fonciere', 'prix_m2']:
        if col in df_display.columns:
            df_display[col] = df_display[col].apply(
                lambda x: f"{x:,.0f} €" + ("/m²" if col == 'prix_m2' else "")
            )
    
    st.dataframe(df_display[available_cols], use_container_width=True, hide_index=True)

# --- Pied de page ---
st.markdown("---")
st.markdown(
    f"""
    <div style='text-align: center; color: grey; padding: 10px;'>
        <b>Source :</b> data.gouv.fr - DVF 2025 - Paris (75)<br>
        <b>Données :</b> {len(df_filtre):,} transactions affichées<br>
        <b>Mise à jour :</b> {datetime.now().strftime('%d/%m/%Y %H:%M')}
    </div>
    """,
    unsafe_allow_html=True
)
