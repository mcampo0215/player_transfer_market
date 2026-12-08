CREATE DATABASE IF NOT EXISTS player_transfer_market;
USE player_transfer_market;

DROP TABLE IF EXISTS transfers;
DROP TABLE IF EXISTS players;
DROP TABLE IF EXISTS clubs;

CREATE TABLE clubs (
    club_id INT NOT NULL,
    club_name VARCHAR(50),
    league VARCHAR(50),
    country VARCHAR(50),
    PRIMARY KEY (club_id)
);

CREATE TABLE players (
    player_id INT NOT NULL,
    club_id INT,
    name VARCHAR(50),
    age INT,
    nationality VARCHAR(50),
    market_value INT,
    PRIMARY KEY (player_id),
    FOREIGN KEY (club_id) REFERENCES clubs (club_id)
);

CREATE TABLE transfers (
    transfer_id INT NOT NULL,
    player_id INT,
    from_club_id INT,
    to_club_id INT,
    transfer_fee INT,
    market_value_at_transfer INT,
    transfer_date DATE,
    PRIMARY KEY (transfer_id),
    FOREIGN KEY (player_id) REFERENCES players (player_id),
    FOREIGN KEY (from_club_id) REFERENCES clubs (club_id),
    FOREIGN KEY (to_club_id) REFERENCES clubs (club_id)
);

INSERT INTO clubs (club_id, club_name, league, country) VALUES
    (1, 'Real Madrid', 'La Liga', 'Spain'),
    (2, 'Borussia Dortmund', 'Bundesliga', 'Germany'),
    (3, 'Arsenal', 'Premier League', 'England'),
    (4, 'West Ham United', 'Premier League', 'England'),
    (5, 'Chelsea', 'Premier League', 'England'),
    (6, 'Brighton', 'Premier League', 'England'),
    (7, 'Bayern Munich', 'Bundesliga', 'Germany'),
    (8, 'Tottenham Hotspur', 'Premier League', 'England'),
    (9, 'Paris Saint-Germain', 'Ligue 1', 'France'),
    (10, 'Al Hilal', 'Saudi Pro League', 'Saudi Arabia'),
    (11, 'Eintracht Frankfurt', 'Bundesliga', 'Germany'),
    (12, 'Manchester United', 'Premier League', 'England'),
    (13, 'Liverpool', 'Premier League', 'England'),
    (14, 'RB Leipzig', 'Bundesliga', 'Germany'),
    (15, 'Manchester City', 'Premier League', 'England'),
    (16, 'Barcelona', 'La Liga', 'Spain'),
    (17, 'Newcastle United', 'Premier League', 'England'),
    (18, 'AC Milan', 'Serie A', 'Italy'),
    (19, 'Inter Milan', 'Serie A', 'Italy'),
    (20, 'Ajax', 'Eredivisie', 'Netherlands');

INSERT INTO players (player_id, club_id, name, age, nationality, market_value) VALUES
    (1, 1, 'Jude Bellingham', 20, 'England', 120000000),
    (2, 3, 'Declan Rice', 24, 'England', 90000000),
    (3, 5, 'Moises Caicedo', 21, 'Ecuador', 90000000),
    (4, 7, 'Harry Kane', 30, 'England', 90000000),
    (5, 10, 'Neymar Jr', 31, 'Brazil', 60000000),
    (6, 9, 'Randal Kolo Muani', 24, 'France', 80000000),
    (7, 3, 'Kai Havertz', 24, 'Germany', 60000000),
    (8, 12, 'Mason Mount', 24, 'England', 60000000),
    (9, 13, 'Dominik Szoboszlai', 22, 'Hungary', 50000000),
    (10, 15, 'Josko Gvardiol', 21, 'Croatia', 75000000),
    (11, 5, 'Cole Palmer', 21, 'England', 20000000),
    (12, 13, 'Alexis Mac Allister', 24, 'Argentina', 65000000);

INSERT INTO transfers (transfer_id, player_id, from_club_id, to_club_id, transfer_fee, market_value_at_transfer, transfer_date) VALUES
    (1, 1, 2, 1, 103000000, 120000000, '2023-06-14'),
    (2, 2, 4, 3, 116600000, 90000000, '2023-07-15'),
    (3, 3, 6, 5, 116000000, 90000000, '2023-08-14'),
    (4, 4, 8, 7, 95000000, 90000000, '2023-08-12'),
    (5, 5, 9, 10, 90000000, 60000000, '2023-08-15'),
    (6, 6, 11, 9, 95000000, 80000000, '2023-09-01'),
    (7, 7, 5, 3, 75000000, 60000000, '2023-06-28'),
    (8, 8, 5, 12, 64000000, 60000000, '2023-07-05'),
    (9, 9, 14, 13, 70000000, 50000000, '2023-07-02'),
    (10, 10, 14, 15, 90000000, 75000000, '2023-08-05'),
    (11, 11, 15, 5, 47000000, 20000000, '2023-09-01'),
    (12, 12, 6, 13, 42000000, 65000000, '2023-06-08');
