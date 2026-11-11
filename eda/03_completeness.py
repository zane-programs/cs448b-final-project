# /// script
# requires-python = ">=3.10"
# dependencies = ["duckdb", "pandas", "pyarrow"]
# ///
"""Field completeness over time. "known" = the column is not NULL; "true" = the tag is True.
The gap between the two is the point: in Stanfood rows a tag is either True or NULL (never False).

    uv run eda/03_completeness.py [DATA_DIR]
"""
from common import connect, show

con = connect()
FIELDS = """
  round(100*avg((ingredients is not null)::int),1) ingredients,
  round(100*avg(has_allergen_data::int),1) allergens,
  round(100*avg((trace_allergens is not null)::int),1) trace_allergens,
  round(100*avg((is_vegetarian is not null)::int),1) veg_known,
  round(100*avg((is_vegan is not null)::int),1) vegan_known,
  round(100*avg((is_gluten_free is not null)::int),1) gf_known,
  round(100*avg((is_halal is not null)::int),1) halal_known,
  round(100*avg((is_kosher is not null)::int),1) kosher_known,
  round(100*avg((recipe_id is not null)::int),1) recipe_id,
  round(100*avg((food_id is not null)::int),1) food_id,
  round(100*avg((photo_url is not null)::int),1) photo_url
"""
show(con, "Percent of rows with each field present, by term", f"select term(date) term, count(*) n_rows, {FIELDS} from d group by 1 order by 1")
show(con, "Percent of rows with each field present, by source", f"select source, count(*) n_rows, {FIELDS} from d group by 1 order by 2 desc")
show(con, "Published tags: percent of rows True vs percent explicitly False, by term", """
select term(date) term,
  round(100*avg(coalesce(is_vegetarian,false)::int),1) veg_true, round(100*avg((is_vegetarian=false)::int),1) veg_false,
  round(100*avg(coalesce(is_vegan,false)::int),1) vegan_true, round(100*avg((is_vegan=false)::int),1) vegan_false,
  round(100*avg(coalesce(is_gluten_free,false)::int),1) gf_true, round(100*avg((is_gluten_free=false)::int),1) gf_false,
  round(100*avg(coalesce(is_halal,false)::int),1) halal_true, round(100*avg((is_halal=false)::int),1) halal_false,
  round(100*avg((allergens='')::int),1) allergens_none_declared
from d group by 1 order by 1""")
for label, expr in [("own ingredient list", "(ingredients is not null)"), ("vegetarian tag known", "(is_vegetarian is not null)"),
                    ("vegetarian tag True", "coalesce(is_vegetarian,false)"), ("photo_url", "(photo_url is not null)"),
                    ("inferred_vegetarian = unknown", "(inferred_vegetarian='unknown')")]:
    show(con, f"Term x hall, from 2024-03-26: % of rows with {label}",
         f"pivot (select term(date) term, hall, round(100*avg({expr}::int)) p from d where date >= '2024-03-26' group by all) on hall using max(p) order by term")
show(con, "Diet classifier: evidence basis and unknown share by term (% of rows)", """
select term(date) term, round(100*avg((inferred_vegetarian='unknown')::int),1) veg_unknown,
  round(100*avg((inferred_vegan='unknown')::int),1) vegan_unknown,
  round(100*avg((vegetarian_basis='ingredients')::int),1) basis_own_ingredients,
  round(100*avg((vegetarian_basis='borrowed_ingredients')::int),1) basis_borrowed,
  round(100*avg((vegetarian_basis in ('dish_name','name_model','allergens'))::int),1) basis_name_or_allergen,
  round(100*avg((vegetarian_basis='none')::int),1) basis_none,
  median(diet_donor_gap_days) median_donor_gap_days
from d group by 1 order by 1""")
show(con, "Ingredients: own vs borrowable by name from any source, by term (% of rows)", """
with w as (select distinct dish_key from a where ingredients is not null)
select term(date) term, count(*) n_rows, round(100.0*avg((ingredients is not null)::int),1) own,
       round(100.0*avg((dish_key in (select * from w))::int),1) own_or_same_name_elsewhere from d group by 1 order by 1""")
