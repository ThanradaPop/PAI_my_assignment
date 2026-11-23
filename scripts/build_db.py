from src.loader import DataLoader
from src.cleaner import DataCleaner
from src.database import DatabaseManager
from src.repository import BasketRepository

raw = DataLoader("data/raw/Supermarket_dataset_PAI.csv").load() #load data from the raw CSV file
clean, report = DataCleaner().clean(raw) #clean data
print(report)

with DatabaseManager("basket.db") as db: #create a database connection and load the cleaned data into the database
    db.create_schema("sql/schema.sql")
    repo = BasketRepository(db)
    repo.load_cleaned(clean)
    print(repo.count("fact_basket_item"), "fact rows")
