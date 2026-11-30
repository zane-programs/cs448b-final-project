"""Field completeness over time. "known" = the column is not NULL; "true" = the tag is True.
The gap between the two is the point: in Stanfood rows a tag is either True or NULL (never False).
(Stanfood's foodId and photo are not on the menu view: photos never leave the build tables.)

    uv run tools/eda/03_completeness.py
"""
from common import connect, has_diet_labels, show

con = connect()
DIET = has_diet_labels(con)
VEG = "final_vegetarian" if DIET else "NULL::VARCHAR"
VEGAN = "final_vegan" if DIET else "NULL::VARCHAR"
FIELDS = """
  round(100*avg((ingredients is not null)::int),1) ingredients,
  round(100*avg((allergens is not null)::int),1) allergens,
  round(100*avg((trace_allergens is not null)::int),1) trace_allergens,
  round(100*avg((is_vegetarian is not null)::int),1) veg_known,
  round(100*avg((is_vegan is not null)::int),1) vegan_known,
  round(100*avg((is_gluten_free is not null)::int),1) gf_known,
  round(100*avg((is_halal is not null)::int),1) halal_known,
  round(100*avg((recipe_code is not null)::int),1) recipe_code
"""
show(con, "Percent of rows with each field present, by term", f"select term, count(*) n_rows, {FIELDS} from menu group by term, term_start order by term_start")
show(con, "Percent of rows with each field present, by source", f"select source, count(*) n_rows, {FIELDS} from menu group by 1 order by 2 desc")
show(con, "Published tags: percent of rows True vs percent explicitly False, by term", """
select term,
  round(100*avg(coalesce(is_vegetarian,false)::int),1) veg_true, round(100*avg((is_vegetarian=false)::int),1) veg_false,
  round(100*avg(coalesce(is_vegan,false)::int),1) vegan_true, round(100*avg((is_vegan=false)::int),1) vegan_false,
  round(100*avg(coalesce(is_gluten_free,false)::int),1) gf_true, round(100*avg((is_gluten_free=false)::int),1) gf_false,
  round(100*avg(coalesce(is_halal,false)::int),1) halal_true, round(100*avg((is_halal=false)::int),1) halal_false,
  round(100*avg((len(allergens)=0)::int),1) allergens_none_declared
from menu group by term, term_start order by term_start""")
show(con, "How to read a missing vegetarian/vegan tag (diet_tag_coverage), % of rows by term", """
pivot (select term_start, term, diet_tag_coverage, round(100.0*n/sum(n) over (partition by term),1) p
       from (select term_start, term, diet_tag_coverage, count(*) n from menu group by all))
on diet_tag_coverage using max(p) order by term_start""")
for label, expr in [("own ingredient list", "(ingredients is not null)"), ("vegetarian tag known", "(is_vegetarian is not null)"),
                    ("vegetarian tag True", "coalesce(is_vegetarian,false)"),
                    ("a missing tag means unknown (diet_tag_coverage = none)", "(diet_tag_coverage='none')"),
                    ("final_vegetarian = unknown", f"({VEG}='unknown')")]:
    show(con, f"Term x hall, from 2024-03-26: % of rows with {label}",
         f"pivot (select term_start, term, hall, round(100*avg({expr}::int)) p from menu where date >= '2024-03-26' group by all) "
         "on hall using max(p) order by term_start")
if DIET:
    show(con, "Diet labels: unknown share, and the basis of the vegetarian label, by term (% of rows)", f"""
    select term, round(100*avg(({VEG}='unknown')::int),1) veg_unknown, round(100*avg(({VEGAN}='unknown')::int),1) vegan_unknown,
      round(100*avg((final_vegetarian_basis='own_list')::int),1) basis_own_list,
      round(100*avg((final_vegetarian_basis='dish_lists')::int),1) basis_dish_lists,
      round(100*avg((final_vegetarian_basis in ('review','allergens','published_tag','restrictive_of_two','owner'))::int),1) basis_other,
      round(100*avg((final_vegetarian_basis='none')::int),1) basis_none
    from menu group by term, term_start order by term_start""")
show(con, "Ingredients: own vs available for the same name in any source row, by term (% of rows)", """
with w as (select distinct dish_key from source_rows where ingredients is not null)
select term, count(*) n_rows, round(100.0*avg((ingredients is not null)::int),1) own,
       round(100.0*avg((dish_key in (select * from w))::int),1) own_or_same_name_elsewhere from menu group by term, term_start order by term_start""")
