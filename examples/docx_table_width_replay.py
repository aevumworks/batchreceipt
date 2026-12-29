"""Actual python-docx writers with zero and nonzero page margins."""
import io,itertools,json
import docx
from docx.shared import Twips
from examples.docx_table_width_receipt import review
def replay():
    rows=[]
    for width,left,right,n in itertools.product((11520,11906),(0,720),(0,1440),(2,3,7)):
        d=docx.Document();sec=d.sections[-1]
        sec.page_width=Twips(width);sec.left_margin=Twips(left);sec.right_margin=Twips(right);sec.gutter=Twips(0)
        table=d.add_table(rows=2,cols=n)
        f=io.BytesIO();d.save(f)
        plan={"page_width_twips":width,"left_twips":left,"right_twips":right,"columns":n}
        r=review(f.getvalue(),plan)
        # Local new-table construction control: allocate integer twips, not
        # a post-render claim or an edit to user documents.
        quotient,remainder=divmod(width-left-right,n)
        for j,column in enumerate(table.columns):
            w=Twips(quotient+(j<remainder));column.width=w
            for row in table.rows:row.cells[j].width=w
        candidate=io.BytesIO();d.save(candidate)
        corrected=review(candidate.getvalue(),plan)
        if not corrected["matched"] or corrected["grid_delta_twips"]!=0:raise ValueError("candidate exact grid")
        rows.append({"plan":plan,"matched":r["matched"],"grid_delta_twips":r["grid_delta_twips"],"cell_grid_differences":r["observed"]["cell_grid_differences"],"explicit_width_control":corrected["matched"]})
    return {"python_docx":docx.__version__,"cases":rows}
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
