from django.http import JsonResponse
from django.shortcuts import render, redirect
import os, joblib
import pandas as pd
import json
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required

# simple crop nutrient recommendations (kg/ha ranges)
CROP_RECOMMENDATIONS = {
	'Rice': {'N': '80-150', 'P2O5': '30-60', 'K2O': '30-60', 'notes': 'Split N applications; ensure adequate water.'},
	'Wheat': {'N': '100-150', 'P2O5': '40-60', 'K2O': '20-40', 'notes': 'Apply most N at tillering and topdress.'},
	'Maize': {'N': '120-200', 'P2O5': '40-80', 'K2O': '40-80', 'notes': 'Split N; place P near seed.'},
	'Barley': {'N': '70-120', 'P2O5': '30-50', 'K2O': '20-40', 'notes': ''},
	'Sorghum': {'N': '60-120', 'P2O5': '20-50', 'K2O': '20-60', 'notes': ''},
	'Millet': {'N': '40-80', 'P2O5': '20-40', 'K2O': '20-40', 'notes': ''},
	'Groundnut': {'N': '20-40', 'P2O5': '40-60', 'K2O': '40-60', 'notes': 'Inoculate seeds with Rhizobium.'},
	'Soybean': {'N': '0-20', 'P2O5': '30-60', 'K2O': '20-40', 'notes': 'Legume — biological N fixation; inoculate.'},
	'Cotton': {'N': '80-150', 'P2O5': '25-50', 'K2O': '40-80', 'notes': ''},
	'Sugarcane': {'N': '150-250', 'P2O5': '50-100', 'K2O': '150-250', 'notes': 'Split doses and maintain K levels.'},
	'Potato': {'N': '150-250', 'P2O5': '75-150', 'K2O': '200-300', 'notes': ''},
	'Tomato': {'N': '100-200', 'P2O5': '60-100', 'K2O': '200-300', 'notes': 'Use fertigation where possible.'},
	'Onion': {'N': '80-150', 'P2O5': '40-80', 'K2O': '80-120', 'notes': ''},
	'Mustard': {'N': '40-80', 'P2O5': '20-60', 'K2O': '20-40', 'notes': ''},
	'Tea': {'N': '100-300', 'P2O5': '25-75', 'K2O': '150-300', 'notes': 'Perennial — split and foliar feeds advised.'},
	'Coffee': {'N': '100-300', 'P2O5': '25-75', 'K2O': '150-300', 'notes': 'Perennial — soil & foliar guidance needed.'},
	'Banana': {'N': '250-350', 'P2O5': '150-200', 'K2O': '200-400', 'notes': ''},
	'Coconut': {'N': '200-400', 'P2O5': '50-150', 'K2O': '200-400', 'notes': ''},
	'Pulses': {'N': '0-20', 'P2O5': '20-40', 'K2O': '20-40', 'notes': 'Legumes benefit from Rhizobium inoculation.'},
}

# simple suitability ranges (temperature °C, rainfall mm, preferred soil types, soil pH range)
SUITABILITY_CRITERIA = {
	'Rice': {'temp': (20, 35), 'rainfall': (800, 2500), 'soils': ['Loamy', 'Sandy', 'Red', 'Black'], 'ph': (5.0, 7.5)},
	'Wheat': {'temp': (10, 25), 'rainfall': (300, 900), 'soils': ['Loamy', 'Red', 'Black'], 'ph': (6.0, 7.5)},
	'Maize': {'temp': (18, 32), 'rainfall': (500, 1200), 'soils': ['Loamy', 'Red', 'Black'], 'ph': (5.5, 7.5)},
	'Barley': {'temp': (6, 24), 'rainfall': (200, 600), 'soils': ['Loamy', 'Red'], 'ph': (6.0, 8.0)},
	'Sorghum': {'temp': (20, 35), 'rainfall': (300, 900), 'soils': ['Loamy', 'Sandy'], 'ph': (5.5, 7.5)},
	'Millet': {'temp': (25, 35), 'rainfall': (200, 600), 'soils': ['Sandy', 'Loamy'], 'ph': (5.0, 7.5)},
	'Groundnut': {'temp': (20, 32), 'rainfall': (500, 1200), 'soils': ['Sandy', 'Loamy'], 'ph': (5.0, 7.0)},
	'Soybean': {'temp': (20, 30), 'rainfall': (500, 1200), 'soils': ['Loamy', 'Red'], 'ph': (5.5, 7.5)},
	'Cotton': {'temp': (21, 30), 'rainfall': (500, 1200), 'soils': ['Loamy', 'Black'], 'ph': (5.5, 7.5)},
	'Sugarcane': {'temp': (20, 35), 'rainfall': (1000, 2500), 'soils': ['Loamy', 'Black'], 'ph': (5.5, 7.5)},
	'Potato': {'temp': (15, 22), 'rainfall': (400, 1000), 'soils': ['Loamy'], 'ph': (5.0, 6.5)},
	'Tomato': {'temp': (18, 30), 'rainfall': (400, 1000), 'soils': ['Loamy'], 'ph': (5.5, 7.0)},
	'Onion': {'temp': (13, 25), 'rainfall': (400, 900), 'soils': ['Loamy', 'Sandy'], 'ph': (6.0, 7.5)},
	'Mustard': {'temp': (10, 25), 'rainfall': (300, 800), 'soils': ['Loamy'], 'ph': (6.0, 7.5)},
	'Tea': {'temp': (18, 30), 'rainfall': (1200, 3000), 'soils': ['Loamy', 'Red'], 'ph': (4.5, 6.5)},
	'Coffee': {'temp': (15, 28), 'rainfall': (1000, 2500), 'soils': ['Loamy', 'Red'], 'ph': (5.0, 6.5)},
	'Banana': {'temp': (20, 35), 'rainfall': (1000, 2500), 'soils': ['Loamy', 'Black'], 'ph': (5.5, 7.0)},
	'Coconut': {'temp': (24, 32), 'rainfall': (1000, 2500), 'soils': ['Sandy', 'Loamy'], 'ph': (5.0, 8.0)},
	'Pulses': {'temp': (18, 30), 'rainfall': (300, 900), 'soils': ['Loamy', 'Red'], 'ph': (6.0, 7.5)},
}

# Example district-level defaults (avg temperature °C, avg rainfall mm, common soil, avg pH)
DISTRICT_INFO = {
	'Guntur': {'avg_temp': 28.0, 'avg_rainfall': 800.0, 'soil': 'Loamy', 'avg_ph': 7.0},
	'Vinukonda': {'avg_temp': 29.0, 'avg_rainfall': 700.0, 'soil': 'Red', 'avg_ph': 6.8},
	'Palnadu': {'avg_temp': 27.0, 'avg_rainfall': 750.0, 'soil': 'Loamy', 'avg_ph': 6.9},
	'Krishna': {'avg_temp': 27.5, 'avg_rainfall': 900.0, 'soil': 'Black', 'avg_ph': 6.8},
	'Hyderabad': {'avg_temp': 30.0, 'avg_rainfall': 650.0, 'soil': 'Red', 'avg_ph': 7.1},
}


@login_required(login_url='login')
def index(request):
	# local video path for templates
	local_video_url = '/static/prediction/videos/4228261-uhd_3840_2160_30fps.mp4'
	context = {'prediction': None, 'error': None, 'r2': None, 'initial': {}}
	# populate initial values from GET params so form can be prefilled when returning from results
	if request.method == 'GET' and request.GET:
		for k in ['soil_ph', 'temperature', 'nitrogen', 'phosphorus', 'potassium', 'no_of_crops', 'soil_type', 'rainfall_mm', 'price_per_tonne', 'crop_type', 'no_of_tons', 'district']:
			if k in request.GET:
				context['initial'][k] = request.GET.get(k)
	if request.method == 'POST':
		try:
			fnames = ['soil_ph', 'temperature', 'nitrogen', 'phosphorus', 'potassium']
			features = [float(request.POST.get(n, 0)) for n in fnames]
			# read additional inputs (not used by current model)
			no_of_crops = int(request.POST.get('no_of_crops', 1)) if request.POST.get('no_of_crops') else 1
			soil_type = request.POST.get('soil_type', '')
			crop_type = request.POST.get('crop_type', '')
			district = request.POST.get('district', '')
			# optional manual tons override (total tons per crop)
			no_of_tons = None
			if request.POST.get('no_of_tons'):
				try:
					no_of_tons = float(request.POST.get('no_of_tons'))
				except Exception:
					no_of_tons = None
			rainfall_mm = float(request.POST.get('rainfall_mm', 0)) if request.POST.get('rainfall_mm') else 0.0
			context['inputs'] = {'no_of_crops': no_of_crops, 'soil_type': soil_type, 'rainfall_mm': rainfall_mm, 'crop_type': crop_type, 'no_of_tons': no_of_tons, 'district': district}
			# generate an edit link returning to index with current inputs as query params
			from urllib.parse import urlencode
			params = {
				'soil_ph': request.POST.get('soil_ph', ''),
				'temperature': request.POST.get('temperature', ''),
				'nitrogen': request.POST.get('nitrogen', ''),
				'phosphorus': request.POST.get('phosphorus', ''),
				'potassium': request.POST.get('potassium', ''),
				'no_of_crops': no_of_crops,
				'soil_type': soil_type,
				'rainfall_mm': rainfall_mm,
				'price_per_tonne': request.POST.get('price_per_tonne', ''),
				'crop_type': crop_type,
				'no_of_tons': request.POST.get('no_of_tons', ''),
				'district': district,
			}
			context['edit_link'] = f"/?{urlencode(params)}"
			model_path = os.path.join(os.path.dirname(__file__), 'model_files', 'yield_model.joblib')
			model_path = os.path.abspath(model_path)
			if os.path.exists(model_path):
				model = joblib.load(model_path)
				pred = model.predict([features])[0]
				# allow manual override of predicted tons
				if no_of_tons is not None and no_of_tons > 0:
					final_pred = float(no_of_tons)
					context['used_manual_tons'] = True
				else:
					final_pred = float(pred)
					context['used_manual_tons'] = False
				context['prediction'] = float(final_pred)
				# price per tonne (INR) input for income calculation
				price_per_tonne = float(request.POST.get('price_per_tonne', 20000)) if request.POST.get('price_per_tonne') else 20000.0
				context['price_per_tonne'] = price_per_tonne
				# compute estimated income in INR (assume prediction is tonnes per crop)
				try:
					income = float(final_pred) * float(price_per_tonne) * int(no_of_crops)
					context['income_inr'] = round(float(income), 2)
					context['income_formatted'] = f"{income:,.2f}"
				except Exception:
					context['income_inr'] = None
					context['income_formatted'] = None
				# compute R2 if sample data exists
				sample_csv = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'sample_data.csv')
				sample_csv = os.path.abspath(sample_csv)
				if os.path.exists(sample_csv):
					try:
						df = pd.read_csv(sample_csv)
						X = df[['soil_ph', 'temperature', 'nitrogen', 'phosphorus', 'potassium']]
						y = df['yield']
						r2 = model.score(X, y)
						context['r2'] = round(float(r2), 4)
					except Exception:
						context['r2'] = None
				# add crop nutrient recommendation (if available)
				rec = CROP_RECOMMENDATIONS.get(crop_type)
				if rec:
					context['recommendation'] = rec
			else:
				context['prediction'] = round(sum(features) / len(features), 4)
		except Exception as e:
			context['error'] = str(e)
	# attach video url so templates can show same background
	context['local_video_url'] = local_video_url
	return render(request, 'prediction/index.html', context)


@login_required(login_url='login')
def predict(request):
	try:
		fnames = ['soil_ph', 'temperature', 'nitrogen', 'phosphorus', 'potassium']
		features = [float(request.GET.get(n, 0)) for n in fnames]
		model_path = os.path.join(os.path.dirname(__file__), 'model_files', 'yield_model.joblib')
		model_path = os.path.abspath(model_path)
		if os.path.exists(model_path):
			model = joblib.load(model_path)
			pred = model.predict([features])[0]
		else:
			pred = sum(features) / len(features)
		return JsonResponse({'prediction': float(pred)})
	except Exception as e:
		return JsonResponse({'error': str(e)}, status=400)


@login_required(login_url='login')
def result(request):
	"""Dedicated result view: accepts POST from the form and renders a full result page."""
	context = {'prediction': None, 'error': None, 'r2': None, 'inputs': None, 'recommendation': None}
	try:
		if request.method != 'POST':
			return render(request, 'prediction/result.html', context)


		# charts view is implemented as a top-level view (see below)

		fnames = ['soil_ph', 'temperature', 'nitrogen', 'phosphorus', 'potassium']
		features = [float(request.POST.get(n, 0)) for n in fnames]
		no_of_crops = int(request.POST.get('no_of_crops', 1)) if request.POST.get('no_of_crops') else 1
		soil_type = request.POST.get('soil_type', '')
		crop_type = request.POST.get('crop_type', '')
		no_of_tons = None
		if request.POST.get('no_of_tons'):
			try:
				no_of_tons = float(request.POST.get('no_of_tons'))
			except Exception:
				no_of_tons = None
		rainfall_mm = float(request.POST.get('rainfall_mm', 0)) if request.POST.get('rainfall_mm') else 0.0
		context['inputs'] = {'no_of_crops': no_of_crops, 'soil_type': soil_type, 'rainfall_mm': rainfall_mm, 'crop_type': crop_type, 'no_of_tons': no_of_tons}

		from urllib.parse import urlencode
		params = {
			'soil_ph': request.POST.get('soil_ph', ''),
			'temperature': request.POST.get('temperature', ''),
			'nitrogen': request.POST.get('nitrogen', ''),
			'phosphorus': request.POST.get('phosphorus', ''),
			'potassium': request.POST.get('potassium', ''),
			'no_of_crops': no_of_crops,
			'soil_type': soil_type,
			'rainfall_mm': rainfall_mm,
			'price_per_tonne': request.POST.get('price_per_tonne', ''),
			'crop_type': crop_type,
			'no_of_tons': request.POST.get('no_of_tons', ''),
		}
		context['edit_link'] = f"/index/?{urlencode(params)}"

		model_path = os.path.join(os.path.dirname(__file__), 'model_files', 'yield_model.joblib')
		model_path = os.path.abspath(model_path)
		if os.path.exists(model_path):
			model = joblib.load(model_path)
			pred = model.predict([features])[0]
			if no_of_tons is not None and no_of_tons > 0:
				final_pred = float(no_of_tons)
				context['used_manual_tons'] = True
			else:
				final_pred = float(pred)
				context['used_manual_tons'] = False
			context['prediction'] = float(final_pred)

			price_per_tonne = float(request.POST.get('price_per_tonne', 20000)) if request.POST.get('price_per_tonne') else 20000.0
			context['price_per_tonne'] = price_per_tonne
			try:
				income = float(final_pred) * float(price_per_tonne) * int(no_of_crops)
				context['income_inr'] = round(float(income), 2)
				context['income_formatted'] = f"{income:,.2f}"
			except Exception:
				context['income_inr'] = None
				context['income_formatted'] = None

			# compute r2 if combined data exists
			sample_csv = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'combined_data.csv')
			sample_csv = os.path.abspath(sample_csv)
			if os.path.exists(sample_csv):
				try:
					df = pd.read_csv(sample_csv)
					if set(['soil_ph', 'temperature', 'nitrogen', 'phosphorus', 'potassium']).issubset(df.columns) and 'yield' in df.columns:
						X = df[['soil_ph', 'temperature', 'nitrogen', 'phosphorus', 'potassium']]
						y = df['yield']
						r2 = model.score(X, y)
						context['r2'] = round(float(r2), 4)
				except Exception:
					context['r2'] = None

			# recommendation
			rec = CROP_RECOMMENDATIONS.get(crop_type)
			if rec:
				context['recommendation'] = rec
				# compute nutrient percentage suggestions
				try:
					def parse_range(s):
						parts = str(s).split('-')
						if len(parts) == 2:
							return float(parts[0]), float(parts[1])
						# fallback single value
						return float(parts[0]), float(parts[0])
					N_min, N_max = parse_range(rec.get('N', '0-0'))
					P_min, P_max = parse_range(rec.get('P2O5', '0-0'))
					K_min, K_max = parse_range(rec.get('K2O', '0-0'))
					N_mid = (N_min + N_max) / 2.0 if (N_min + N_max) > 0 else 0.0
					P_mid = (P_min + P_max) / 2.0 if (P_min + P_max) > 0 else 0.0
					K_mid = (K_min + K_max) / 2.0 if (K_min + K_max) > 0 else 0.0
					user_N = float(request.POST.get('nitrogen', 0)) if request.POST.get('nitrogen') else 0.0
					user_P = float(request.POST.get('phosphorus', 0)) if request.POST.get('phosphorus') else 0.0
					user_K = float(request.POST.get('potassium', 0)) if request.POST.get('potassium') else 0.0
					def pct_present(user_val, rec_mid):
						if rec_mid <= 0:
							return 0.0
						return round(min(100.0, (user_val / rec_mid) * 100.0), 1)
					def pct_to_apply(user_val, rec_mid):
						p = pct_present(user_val, rec_mid)
						return round(max(0.0, 100.0 - p), 1)
					# compute per-crop application amounts (kg per 1 crop)
					per_crop_div = max(1, int(no_of_crops)) if 'no_of_crops' in locals() or 'no_of_crops' in globals() else max(1, int(request.POST.get('no_of_crops', 1) or 1))
					context['nutrient_percentages'] = {
						'N': {
							'min': N_min, 'max': N_max, 'mid': N_mid,
							'present_pct': pct_present(user_N, N_mid),
							'apply_pct': pct_to_apply(user_N, N_mid),
							'apply_kg': round(max(0.0, N_mid - user_N), 1),
							'apply_kg_per_crop': round(max(0.0, N_mid - user_N) / per_crop_div, 2),
						},
						'P2O5': {
							'min': P_min, 'max': P_max, 'mid': P_mid,
							'present_pct': pct_present(user_P, P_mid),
							'apply_pct': pct_to_apply(user_P, P_mid),
							'apply_kg': round(max(0.0, P_mid - user_P), 1),
							'apply_kg_per_crop': round(max(0.0, P_mid - user_P) / per_crop_div, 2),
						},
						'K2O': {
							'min': K_min, 'max': K_max, 'mid': K_mid,
							'present_pct': pct_present(user_K, K_mid),
							'apply_pct': pct_to_apply(user_K, K_mid),
							'apply_kg': round(max(0.0, K_mid - user_K), 1),
							'apply_kg_per_crop': round(max(0.0, K_mid - user_K) / per_crop_div, 2),
						},
					}
				except Exception:
					context['nutrient_percentages'] = None

					# compute crop suitability suggestions based on inputs
				try:
					# read inputs with district fallback
					district = request.POST.get('district', '')
					district_info = DISTRICT_INFO.get(district) if district else None
					if request.POST.get('temperature'):
						temp_val = float(request.POST.get('temperature', 0))
					elif district_info:
						temp_val = district_info.get('avg_temp')
					else:
						temp_val = None
					if request.POST.get('rainfall_mm'):
						rain_val = float(request.POST.get('rainfall_mm', 0))
					elif district_info:
						rain_val = district_info.get('avg_rainfall')
					else:
						rain_val = None
					soil = request.POST.get('soil_type', '') or (district_info.get('soil') if district_info else '')
					if request.POST.get('soil_ph'):
						soil_ph = float(request.POST.get('soil_ph'))
					elif district_info:
						soil_ph = district_info.get('avg_ph')
					else:
						soil_ph = None
					context['inputs']['district'] = district
					scores = []
					for crop, crit in SUITABILITY_CRITERIA.items():
						score = 0
						reasons = []
						# temperature
						if temp_val is not None:
							if crit['temp'][0] <= temp_val <= crit['temp'][1]:
								score += 1; reasons.append('temperature OK')
							else:
								reasons.append('temperature mismatch')
						# rainfall
						if rain_val is not None:
							if crit['rainfall'][0] <= rain_val <= crit['rainfall'][1]:
								score += 1; reasons.append('rainfall OK')
							else:
								reasons.append('rainfall mismatch')
						# soil type
						if soil:
							if soil in crit.get('soils', []):
								score += 1; reasons.append('soil type OK')
							else:
								reasons.append('soil type mismatch')
						# soil ph
						if soil_ph is not None:
							if crit['ph'][0] <= soil_ph <= crit['ph'][1]:
								score += 1; reasons.append('soil pH OK')
							else:
								reasons.append('soil pH mismatch')
						# normalize score (max 4)
						max_possible = 4.0
						score_pct = round((score / max_possible) * 100.0, 1)
						scores.append({'crop': crop, 'score_pct': score_pct, 'score': score, 'reasons': reasons})
					# only include crops with strong matches (>=75% match)
					matched = [s for s in scores if s['score_pct'] >= 75.0]
					# sort matches by score and take top 3
					matched = sorted(matched, key=lambda x: x['score_pct'], reverse=True)[:3]
					context['suitable_crops'] = matched
				except Exception:
					context['suitable_crops'] = None
		else:
			context['prediction'] = round(sum(features) / len(features), 4)

	except Exception as e:
		context['error'] = str(e)
	return render(request, 'prediction/result.html', context)


def charts(request):
	"""Render charts using sample data (combined_data.csv) with Chart.js"""
	chart_context = {'has_data': False}
	try:
		sample_csv = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'combined_data.csv')
		sample_csv = os.path.abspath(sample_csv)
		if os.path.exists(sample_csv):
			df = pd.read_csv(sample_csv)
			# basic line: yield over samples
			yields = df['yield'].astype(float).tolist()
			labels = [f"S{i+1}" for i in range(len(yields))]

			# scatter datasets: nutrient vs yield (x=nutrient, y=yield)
			scatter_n = [{'x': float(r['nitrogen']), 'y': float(r['yield'])} for _, r in df.iterrows()]
			scatter_p = [{'x': float(r['phosphorus']), 'y': float(r['yield'])} for _, r in df.iterrows()]
			scatter_k = [{'x': float(r['potassium']), 'y': float(r['yield'])} for _, r in df.iterrows()]

			# bar: average yield by soil_type (if present)
			if 'soil_type' in df.columns:
				bysoil = df.groupby('soil_type')['yield'].mean().round(2)
				soil_labels = list(bysoil.index.astype(str))
				soil_values = bysoil.tolist()
			else:
				soil_labels = []
				soil_values = []

			chart_context.update({
				'has_data': True,
				'labels': json.dumps(labels),
				'yields': json.dumps(yields),
				'scatter_n': json.dumps(scatter_n),
				'scatter_p': json.dumps(scatter_p),
				'scatter_k': json.dumps(scatter_k),
				'soil_labels': json.dumps(soil_labels),
				'soil_values': json.dumps(soil_values),
			})
	except Exception:
		chart_context['has_data'] = False
	return render(request, 'prediction/charts.html', chart_context)


def home(request):
	"""Landing page with links to login / signup."""
	# local video (served via Django static) — place the file at
	# prediction/static/prediction/videos/4228261-uhd_3840_2160_30fps.mp4
	local_video_url = '/static/prediction/videos/4228261-uhd_3840_2160_30fps.mp4'
	# default Pexels reference — template will embed this URL in an iframe when provided
	context = {'pexels_video_url': 'https://www.pexels.com/', 'local_video_url': local_video_url}
	return render(request, 'prediction/home.html', context)


def signup(request):
	# Custom signup: create new user or update password when username exists
	if request.method == 'POST':
		form = UserCreationForm(request.POST)
		username = request.POST.get('username', '').strip()
		password1 = request.POST.get('password1', '')
		password2 = request.POST.get('password2', '')

		if username and password1:
			existing = User.objects.filter(username=username).first()
			if existing:
				# If user exists, update password when passwords match
				if password1 == password2:
					existing.set_password(password1)
					existing.save()
					return redirect('login')
				else:
					form.add_error('password2', 'Passwords do not match.')
			else:
				if form.is_valid():
					form.save()
					return redirect('login')
	else:
		form = UserCreationForm()
	# Add Bootstrap attributes to form widgets for better UI
	form.fields['username'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Username', 'autofocus': 'autofocus'})
	form.fields['password1'].widget.attrs.update({'class': 'form-control password-input', 'placeholder': 'Password'})
	form.fields['password2'].widget.attrs.update({'class': 'form-control password-input', 'placeholder': 'Confirm password'})
	local_video_url = '/static/prediction/videos/4228261-uhd_3840_2160_30fps.mp4'
	return render(request, 'prediction/signup.html', {'form': form, 'local_video_url': local_video_url})


def login_view(request):
	if request.method == 'POST':
		form = AuthenticationForm(request, data=request.POST)
		if form.is_valid():
			user = form.get_user()
			login(request, user)
			return redirect('index')
	else:
		form = AuthenticationForm(request)
	# Add Bootstrap attributes to authentication form widgets
	form.fields['username'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Username', 'autofocus': 'autofocus'})
	# AuthenticationForm uses 'password' field name
	if 'password' in form.fields:
		form.fields['password'].widget.attrs.update({'class': 'form-control password-input', 'placeholder': 'Password'})
	local_video_url = '/static/prediction/videos/4228261-uhd_3840_2160_30fps.mp4'
	return render(request, 'prediction/login.html', {'form': form, 'local_video_url': local_video_url})


def logout_view(request):
	logout(request)
	return redirect('home')
