import pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import accuracy_score
from sklearn.preprocessing import StandardScaler

def train_model():
    df = pd.read_csv('data/training/train_2020_2024.csv')

    X = df.drop(columns=['win', 'score'])
    y = df['win']

    model = make_pipeline(
        StandardScaler(),
        RandomForestRegressor(
            bootstrap=True,
            max_depth=10,
            max_features='sqrt',
            min_samples_leaf=4,
            min_samples_split=7,
            n_estimators=150,
            random_state=69
        )
    )

    # model = make_pipeline(
    #     StandardScaler(),
    #     RandomForestClassifier(
    #         random_state=69
    #     )
    # )

    # model = make_pipeline(
    #     StandardScaler(),
    #     LogisticRegressionCV(
    #         penalty='elasticnet',
    #         solver='saga',
    #         l1_ratios=[0.1, 0.3, 0.5, 0.7, 0.9],
    #         Cs=10,
    #         cv=5,
    #         max_iter=10000,
    #         scoring='accuracy',
    #         random_state=42
    #     )
    # )

    # X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=69)
    

    

    train = pd.read_csv('data/training/train_2020_2024.csv')
    test = pd.read_csv('data/training/test_2025.csv')

    X_train = train.drop(columns=['win', 'score'])
    y_train = train['win']

    X_test = test.drop(columns=['win', 'score'])
    y_test = test['win']

    # model.fit(X_train, y_train)

    model.fit(X, y)

    import joblib

# # # Save the trained model to a file
    joblib.dump(model, 'models/randomForrest.pkl')

    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)

    y_pred_binary = [1 if pred > 0.5 else 0 for pred in y_pred]

    accuracy = accuracy_score(y_test, y_pred_binary)
    print(f'Accuracy: {accuracy * 100:.2f}%')