-- Q1 Summary totals
SELECT (SELECT SUM(quantity) FROM fact_basket_item) AS records, (SELECT COUNT(*) FROM dim_member) AS members, (SELECT COUNT(*) FROM dim_item) AS items, (SELECT COUNT(*) FROM dim_basket) AS baskets;
-- Q2 Top 3 items
SELECT i.item_name, SUM(f.quantity) AS times_bought FROM fact_basket_item f JOIN dim_item i USING(item_id) GROUP BY i.item_name ORDER BY times_bought DESC, i.item_name LIMIT 3;
-- Q3 Search by member and date range
SELECT d.full_date, i.item_name, f.quantity FROM fact_basket_item f JOIN dim_member m USING(member_id) JOIN dim_date d USING(date_id) JOIN dim_item i USING(item_id) WHERE m.member_number = 1808 AND d.full_date BETWEEN '2015-07-01' AND '2015-08-31' ORDER BY d.full_date, i.item_name;
-- Q4 Customers who bought whole milk also bought
SELECT i2.item_name, COUNT(DISTINCT f2.basket_id) AS shared_baskets FROM fact_basket_item f1 JOIN dim_item i1 ON i1.item_id = f1.item_id JOIN fact_basket_item f2 ON f2.basket_id = f1.basket_id AND f2.item_id <> f1.item_id JOIN dim_item i2 ON i2.item_id = f2.item_id WHERE i1.item_name = 'whole milk' GROUP BY i2.item_name ORDER BY shared_baskets DESC, i2.item_name LIMIT 3;
-- Q5 Monthly basket activity
SELECT d.year, d.month, COUNT(DISTINCT f.basket_id) AS baskets FROM fact_basket_item f JOIN dim_date d USING(date_id) GROUP BY d.year, d.month ORDER BY d.year, d.month;
