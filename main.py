from core import tip_next_round, update_match_data, train_model, create_and_populate_db, process_elos, process_venue_coordinates, process_all_team_distances, generate_features, get_match_features

def main():
    create_and_populate_db()
    # process_elos()
    # process_venue_coordinates()
    # process_all_team_distances()
    # generate_features(2019, 2025).to_csv('data/training/train_2020_2024.csv', index=False)
    # generate_features(2024, 2026).to_csv('data/training/test_2025.csv', index=False)
    # generate_features().to_csv('data/training/training_data.csv', index=False)
    # train_model()
    # print(get_match_features())
    
    # update_match_data()
    # tip_next_round()

if __name__ == "__main__":
    main()