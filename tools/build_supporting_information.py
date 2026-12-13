"""Build the Supporting Information workbook (Data S1, Tables S1-S6) of the Biofpr article.

Usage: python tools/build_supporting_information.py [output.xlsx]
Requires pandas, openpyxl and PyYAML.
"""
import yaml, json, pandas as pd, sys
from pathlib import Path
R=str(Path(__file__).resolve().parents[1])
P=yaml.safe_load(open(f'{R}/config/parameters.yaml'))
EN={  # English source notes (translated from config/parameters.yaml)
'scenario.saf_share_target':'Authors\' definition: 50% of 2050 demand at airports',
'scenario.supply_mode':'"equal" supplies exactly the target share',
'scenario.horizon_years':'Macaúba cycle adopted in the project',
'scenario.allow_oil_sale':'false: all pulp oil goes to HEFA (chain dedicated to SAF)',
'scenario.max_share_degraded_area':'Maximum share of apt degraded pasture converted per microregion (cattle/land-market safeguard)',
'demand.aviation_fuel_2050_PJ':'Fiorini et al. 2023, Environ Res Lett 18:014036 (BLUES)',
'demand.saf_lhv_MJ_per_kg':'Typical Jet A-1 / HEFA-SPK value',
'agro.plants_per_ha':'Colombo et al. 2018, OCL 25:D108',
'agro.fruit_yield_mature_t_ha':'20–24 t/ha in Giraldo Montoya et al. 2021; 25 t/ha in the authors\' 10 ha planting',
'agro.ramp':'Assumption; years 10–30 = 1.0. To be revised with commercial-stand data',
'agro.fruit_fractions.husk':'Colombo et al. 2018','agro.fruit_fractions.pulp':'Colombo et al. 2018',
'agro.fruit_fractions.endocarp':'Colombo et al. 2018','agro.fruit_fractions.kernel':'Colombo et al. 2018',
'agro.pulp_oil_per_t_fruit':'Derived: 20 t/ha × 0.12 = 2.4 t/ha, consistent with 2.5 t/ha (Colombo 2018, conservative scenario) and 2.9 t/ha (Vargas-Carpintero 2021)',
'agro.kernel_oil_per_t_fruit':'Derived: 0.5 t/ha (Vargas-Carpintero et al. 2021)',
'agro.implantation_cost_usd_ha':'About R$ 16,000/ha in the first 5 years (Souza & Payer, SIA-UFV 2021) / 5.5 R$/US$',
'agro.implantation_profile':'Time profile of establishment cost',
'agro.maintenance_cost_usd_ha_yr':'Crop management and production fertilization',
'agro.harvest_cost_usd_t_fruit':'Harvest and in-field transport',
'agro.land_rent_usd_ha_yr':'Lease of degraded pasture (about R$ 600/ha·yr)',
'agro.implantation_ghg_kg_ha':'Lime, seedlings, soil preparation',
'agro.annual_ghg_kg_ha_mature':'N 80 kg (production 4.0 kg CO2e/kg N + direct N2O 1%, IPCC), P2O5 30, K2O 60, diesel 40 L',
'agro.harvest_diesel_L_t_fruit':'Mechanized/semi-mechanized harvest',
'agro.diesel_ghg_kg_L':'Combustion 2.68 + production about 0.5',
'carbon.biomass_C_max_t_ha':'Conservative value derived from 0.22 t C/plant × 400 plants = 88 t C/ha (Embrapa)',
'carbon.biomass_k':'Logistic rate','carbon.biomass_t0':'Inflection point',
'carbon.pasture_biomass_C_t_ha':'Degraded pasture biomass (IPCC tropical grassland)',
'carbon.biomass_accounting':'Average stock over the cycle',
'carbon.SOC_ref_t_ha':'IPCC 2019, tropical moist, low-activity clay soils',
'carbon.F_MG_severe':'IPCC 2019, severely degraded grassland','carbon.F_MG_intermediate':'IPCC 2019, moderately degraded grassland',
'carbon.F_MG_macauba':'Perennial with nominal management (IPCC 2019)','carbon.soil_transition_years':'IPCC default (D = 20 yr)',
'mill.capex_usd_per_t_fruit_yr':'Drying, depulping, pressing, endocarp cracking','mill.opex_usd_t_fruit':'Labour, maintenance, inputs',
'mill.electricity_kWh_t_fruit':'Pressing and handling','mill.heat_GJ_t_fruit':'Fruit drying; supplied by husk/endocarp',
'mill.LHV_endocarp_MJ_kg':'Range in Evaristo et al. 2016','mill.LHV_husk_MJ_kg':'Air-dried husk (epicarp)',
'mill.boiler_eff_biomass':'Biomass boiler','mill.cake_per_t_fruit':'Pulp and kernel cakes (mass balance)',
'hefa.saf_per_t_oil':'Capaz et al. 2021, Table 1 (palm oil)','hefa.rd_per_t_oil':'Capaz et al. 2021, Table 1',
'hefa.naphtha_per_t_oil':'Capaz et al. 2021, Table 1','hefa.h2_kg_t_oil':'Capaz et al. 2021 (palm oil)',
'hefa.heat_GJ_t_oil':'External process heat','hefa.electricity_kWh_t_oil':'Compression/PSA',
'hefa.pretreatment_usd_t_oil':'Pre-treatment of high-acidity pulp oil','hefa.var_opex_usd_t_oil':'Catalysts, chemicals, utilities (except H2, heat, electricity)',
'hefa.capex_ref_musd':'Tao et al. 2017: 341–354 MUS$ (2016) for 788 t/d of oil; updated ×1.35 (CEPCI)',
'hefa.capex_ref_cap_kt_oil':'Tao et al. 2017: 788 short ton/d × 0.907 × 365 × 0.9','hefa.capex_scale_exp':'Typical scale factor',
'hefa.module_sizes_kt_oil':'Discrete modules (Acelen project: about 1 billion L/yr ≈ 1 Mt of oil)','hefa.fixed_opex_frac_capex':'Maintenance, insurance, staff',
'hefa.build_year':'Construction before first harvest (year 4)',
'utilities.electricity_cost_usd_kWh':'Industrial tariff','utilities.electricity_ghg_kg_kWh':'Brazilian grid (SIN) average',
'transport.road_tortuosity':'Road / great-circle distance ratio','transport.cost_usd_tkm':'Road freight, bulk (about R$ 0.25/t·km)',
'transport.fixed_cost_usd_t':'Loading/unloading','transport.ghg_kg_tkm':'Truck > 32 t (Ecoinvent order of magnitude)',
'prices.saf_usd_t':'SAF price (close to IATA 2024 average of US$ 2316/t)','prices.rd_usd_t':'Renewable diesel (HVO)','prices.naphtha_usd_t':'Renewable naphtha',
'prices.kernel_oil_usd_t':'Lauric oil (palm kernel oil reference)','prices.pulp_oil_usd_t':'Sale of surplus pulp oil (not used: option switched off)',
'prices.cake_usd_t':'Cake for feed','prices.residue_usd_t':'Surplus endocarp/husk at farm gate',
'lca.fossil_jet_ghg_g_MJ':'CORSIA / Capaz et al. 2021','lca.LHV_rd_MJ_kg':'HVO','lca.LHV_naphtha_MJ_kg':'Naphtha',
'lca.GWP':'CH4 28, N2O 265 (IPCC AR5), as in Capaz et al. 2021',
'economics.discount_rate':'Tao et al. 2017 (10% target IRR)','economics.tax_rate':'IRPJ + CSLL (Brazil)',
'economics.depreciation_years':'Linear','economics.brl_per_usd':'Reference exchange rate',
}
UNIT={'ano':'yr','1/ano':'1/yr','plantas/ha':'plants/ha','fruto':'fruit','óleo':'oil','anos':'years','ano>=5':'year ≥ 5','ano 0':'year 0','anos 0–4':'years 0–4','PJ/ano':'PJ/yr','ha·ano':'ha·yr','kt óleo/ano':'kt oil/yr','t fruto fresco/ha·ano':'t fresh fruit/ha·yr'}
def tr_unit(u):
    u=str(u)
    for a,b in sorted(UNIT.items(),key=lambda x:-len(x[0])): u=u.replace(a,b)
    return u
ST={'fonte':'sourced','derivado':'derived','premissa':'assumed'}
rows=[]
def walk(d,pre):
    for k,v in d.items():
        key=f'{pre}.{k}' if pre else k
        if isinstance(v,dict) and 'value' in v:
            val=v['value']; val=', '.join(map(str,val)) if isinstance(val,list) else val
            rows.append([pre,k,val,tr_unit(v.get('unit','')),EN.get(key,v.get('source','')),ST.get(v.get('status'),v.get('status'))])
        elif isinstance(v,dict) and pre in('hydrogen','heat'):
            pass
        elif isinstance(v,dict):
            if pre in ('',) and k in ('hydrogen','heat'):
                for opt,o in v.items():
                    vals='; '.join(f'{a} = {b}' for a,b in o.items() if a not in('source','status'))
                    src={'grey_SMR':'GHG: Spath & Mann 2001 via Capaz et al. 2021; cost assumed','blue_SMR_CCS':'Assumed','green_electrolysis':'Electrolysis with renewable PPA (2035+ cost); assumed',
                         'natural_gas':'Combustion 56.1 (IPCC) + upstream about 10','macauba_residue':'Surplus endocarp/husk (cost = transport, computed in the model); CH4/N2O of combustion','purchased_biomass':'Delivered eucalyptus chips'}[opt]
                    rows.append([k,opt,vals,'US$/kg, kg CO2e/kg' if k=='hydrogen' else 'US$/GJ, kg CO2e/GJ',src,ST.get(o.get('status'))])
            else: walk(v,key)
walk(P,'')
S1=pd.DataFrame(rows,columns=['Group','Parameter','Value','Unit','Source / note','Status'])
S1['Status']=S1['Status'].replace({None:''})
# S2 Pareto
ps=pd.read_csv(f'{R}/results/pareto_summary_apta.csv')
ps=ps[ps.solucao.str.startswith('P')].copy()
ren={'solucao':'Point','VPL_MUSD':'NPV (MUS$)','TIR':'IRR (-)','payback_anos':'Simple payback (yr)','payback_desc_anos':'Discounted payback (yr)','MSP_SAF_USD_t':'MSP of SAF (US$/t)','GHG_cadeia_Mt':'30-yr chain emissions (Mt CO2e)','CI_SAF_gMJ':'CI with carbon stock (g CO2e/MJ)','CI_sem_estoque_gMJ':'CI without carbon stock (g CO2e/MJ)','reducao_vs_fossil':'Reduction vs fossil jet (with stock, -)','area_Mha':'Converted area (Mha)','area_severa_Mha':'Severe-class area (Mha)','SAF_Mt_ano':'SAF (Mt/yr)','oleo_vendido_Mt':'Pulp oil sold (Mt/yr)','CAPEX_agro_MUSD':'Agricultural investment (MUS$)','CAPEX_ind_MUSD':'Industrial investment (MUS$)','H2':'Hydrogen mix','calor':'Heat mix','modulos':'HEFA modules (site:size: count)'}
ps=ps.rename(columns=ren)
# S3 sensitivity
se=pd.read_csv(f'{R}/results/sensibilidade_resumo.csv')
PAR={'Base':'Base case','Produtividade (t fruto/ha·ano)':'Fruit yield (t/ha·yr)','Preço do SAF (US$/t)':'SAF price (US$/t)','Preços dos coprodutos':'Co-product prices','Custo do H2 verde (US$/kg)':'Green H2 cost (US$/kg)','Taxa de desconto':'Discount rate','CAPEX do HEFA':'HEFA capital cost','Custo de implantação agrícola':'Establishment cost','Carbono máximo na biomassa (t C/ha)':'Maximum biomass carbon (t C/ha)','Emissões agrícolas anuais':'Annual agricultural emissions','Custo do frete':'Freight cost','Cenário: ZARC risco ≤ 30%':'Scenario: ZARC risk ≤ 30%','Cenário: exclui também APAs':'Scenario: APAs also excluded','Cenário: meta de 30% da demanda':'Scenario: 30% of demand'}
se['parametro']=se['parametro'].map(lambda x:PAR.get(x,x)); se['valor']=se['valor'].replace({'base':'base','cenário':'scenario'})
se=se.rename(columns={'caso':'Case','parametro':'Parameter','valor':'Value','VPL_maxVPL_bi':'NPV, max-NPV design (billion US$)','TIR_maxVPL':'IRR, max-NPV design (-)','MSP_maxVPL':'MSP, max-NPV design (US$/t)','CI_maxVPL':'CI with stock, max-NPV design (g CO2e/MJ)','VPL_minGHG_bi':'NPV, min-emission design (billion US$)','MSP_minGHG':'MSP, min-emission design (US$/t)','CI_minGHG':'CI with stock, min-emission design (g CO2e/MJ)','CI_minGHG_sem_estoque':'CI without stock, min-emission design (g CO2e/MJ)','custo_abatimento_USD_tCO2e':'Implicit abatement cost (US$/t CO2e)'})
# S4 airports
ap=pd.read_csv(f'{R}/data/airports_demand_anac2025.csv')
ap=ap.rename(columns={'airport_id':'ICAO','iata':'IATA','name':'Airport','uf':'State','lat':'Latitude','lon':'Longitude','share':'Share of national SAF demand (-)','fuel_L_2025_ANAC_br_carriers':'Fuel loaded 2025, Brazilian carriers (L, ANAC)','group_ANP':'ANP regional group'})
ap['SAF demand at 50% target (t/yr)']=ap['Share of national SAF demand (-)']*6.19213e6
# S5 microregions
rg=pd.read_csv(f'{R}/data/regions_microrregiao_apta.csv',dtype={'region_id':str})
sol=json.load(open(f'{R}/results/solutions_apta.json'))
def area(sname,rid,c): return sol[sname]['area_by_region_ha'].get(rid,{}).get(c,0)
for s,lab in [('max_npv','max NPV'),('min_ghg','min emissions')]:
    rg[f'Converted severe, {lab} (ha)']=[area(s,r,'severe') for r in rg.region_id]
    rg[f'Converted intermediate, {lab} (ha)']=[area(s,r,'intermediate') for r in rg.region_id]
    fl={}
    for k,v in sol[s]['oil_flows_t'].items():
        a,b=k.split('->'); fl.setdefault(a,[]).append(b)
    rg[f'Refinery receiving oil, {lab}']=[', '.join(sorted(set(fl.get(r,[])))) for r in rg.region_id]
rg=rg.drop(columns=['yield_factor','land_rent_factor']).rename(columns={'region_id':'IBGE microregion code','area_severe_ha':'Apt severe degraded pasture (ha)','area_intermediate_ha':'Apt intermediate degraded pasture (ha)','lat':'Latitude','lon':'Longitude','name':'Microregion','uf':'State'})
# Emissions by stage
em=pd.DataFrame({'Stage':['Agriculture','Hydrogen','Transport','Extraction mills','HEFA electricity','HEFA heat','Carbon stock change'],
 'Max NPV (Mt CO2e)':[sol['max_npv']['emissions_Mt'][k] for k in ['E_ag','E_h2','E_transport','E_mill','E_hefa_el','E_heat','E_stock']],
 'Min emissions (Mt CO2e)':[sol['min_ghg']['emissions_Mt'][k] for k in ['E_ag','E_h2','E_transport','E_mill','E_hefa_el','E_heat','E_stock']]})
readme=pd.DataFrame({'Item':['Article','Authors','Contents','S1','S2','S3','S4','S5','S6','Source','Licence'],
 'Description':["From degraded pasture to jet fuel: a profit–climate design of Brazil's macaúba SAF supply chain (Biofuels, Bioproducts and Biorefining, submitted)",
 'Tainara Mendes Ribeiro, Adriano Viana Ensinas (Federal University of Lavras)','Data S1: supporting tables',
 'Table S1. Model parameters with unit, source and status (sourced, derived, assumed)',
 'Table S2. The 11 Pareto-optimal points (AUGMECON), base case',
 'Table S3. One-at-a-time sensitivity and land scenarios, both Pareto extremes re-optimized',
 'Table S4. The 44 airports, demand shares and SAF demand at the 50% target',
 'Table S5. Apt degraded pasture and converted area per microregion (215), with receiving refinery',
 'Table S6. Cumulative 30-year emissions by stage at the two extremes (unrounded values of Table 3)',
 'Generated from config/parameters.yaml and results/ of MacaubaSAF-Opt v1.1.0, https://github.com/biochainplatform/macauba-saf-opt, https://doi.org/10.5281/zenodo.25070876',
 'CC BY 4.0 (tables); code under MIT']})
out=sys.argv[1] if len(sys.argv)>1 else f'{R}/paper/Supporting_Information_S1.xlsx'
with pd.ExcelWriter(out,engine='openpyxl') as w:
    readme.to_excel(w,'README',index=False)
    S1.to_excel(w,'S1_parameters',index=False); ps.to_excel(w,'S2_pareto',index=False); se.to_excel(w,'S3_sensitivity',index=False)
    ap.to_excel(w,'S4_airports',index=False); rg.to_excel(w,'S5_microregions',index=False); em.to_excel(w,'S6_emissions',index=False)
from openpyxl import load_workbook
from openpyxl.styles import Font,Alignment
wb=load_workbook(out)
for ws in wb:
    for c in ws[1]: c.font=Font(bold=True); c.alignment=Alignment(wrap_text=True,vertical='top')
    for col in ws.columns:
        L=max(len(str(c.value)) if c.value is not None else 0 for c in col)
        ws.column_dimensions[col[0].column_letter].width=min(max(10,L+2),70)
    ws.freeze_panes='A2'
wb.save(out)
print(len(S1),len(ps),len(se),len(ap),len(rg))
print('missing EN:',[f'{r[0]}.{r[1]}' for r in rows if f'{r[0]}.{r[1]}' not in EN and r[0] not in ('hydrogen','heat')])
