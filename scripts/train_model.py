import os
import pandas as pd
import joblib
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split

def generate_sample(path):
    df = pd.DataFrame([
        [6.5, 30, 40, 30, 200, 2.5],
        [7.0, 28, 50, 40, 150, 3.2],
        [6.8, 32, 30, 20, 100, 1.8],
        [5.9, 25, 20, 30, 120, 1.0],
        [6.2, 27, 60, 50, 180, 4.0],
    ], columns=['soil_ph','temperature','nitrogen','phosphorus','potassium','yield'])
    os.makedirs(os.path.dirname(path), exist_ok=True)
    df.to_csv(path, index=False)


def train(csv_path='data/sample_data.csv', out_path='prediction/model_files/yield_model.joblib'):
    if not os.path.exists(csv_path):
        os.makedirs(os.path.dirname(csv_path), exist_ok=True)
        generate_sample(csv_path)
    df = pd.read_csv(csv_path)
    X = df[['soil_ph','temperature','nitrogen','phosphorus','potassium']]
    y = df['yield']
    X_train, X_val, y_train, y_val = train_test_split(X,y,test_size=0.2, random_state=42)
    m = RandomForestRegressor(n_estimators=100, random_state=42)
    m.fit(X_train, y_train)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    joblib.dump(m, out_path)
    print('Model saved to', out_path)

if __name__ == '__main__':
    train()
