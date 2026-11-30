"""代码生成 status 列类型一致性回归。"""

import asyncio

from app.modules.generator.gencode.jinja2_template_util import Jinja2TemplateUtil
from app.modules.generator.gencode.schema import GenTableColumnOutSchema, GenTableOutSchema


def _render(python_type: str) -> tuple[str, str]:
    table = GenTableOutSchema(
        id=1,
        table_name="gen_demo",
        table_comment="演示",
        class_name="GenDemo",
        module_name="demo",
        function_name="演示",
        business_name="gen_demo",
        package_name="module_gen_demo",
    )
    table.columns = [
        GenTableColumnOutSchema(
            table_id=1,
            column_name="id",
            column_type="int",
            is_pk=True,
            python_type="int",
            python_field="id",
            is_insert=False,
            is_edit=False,
            is_list=True,
            is_query=False,
            html_type="input",
        ),
        GenTableColumnOutSchema(
            table_id=1,
            column_name="status",
            column_type="varchar(10)" if python_type == "str" else "int",
            column_comment="状态",
            python_type=python_type,
            python_field="status",
            is_insert=True,
            is_edit=True,
            is_list=True,
            is_query=True,
            html_type="radio",
        ),
    ]
    ctx = Jinja2TemplateUtil.prepare_context(table)
    env = Jinja2TemplateUtil.get_env()
    vue = asyncio.run(env.get_template("vue/index.vue.jinja2").render_async(**ctx))
    service = asyncio.run(env.get_template("python/service.py.jinja2").render_async(**ctx))
    return vue, service


def test_status_varchar_generates_string_values():
    vue, service = _render("str")
    assert 'status: "0"' in vue
    assert 'value: "0"' in vue
    assert "status_value = str(data.status)" in service


def test_status_int_generates_numeric_values():
    vue, service = _render("int")
    assert "status: 0" in vue
    assert "value: 0" in vue
    assert "status_value = data.status" in service
