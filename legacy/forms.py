from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, BooleanField, SubmitField, FloatField, IntegerField, SelectField, DateField, TextAreaField
from wtforms.validators import DataRequired, Length, Email, Optional, EqualTo, ValidationError
from models import User

class LoginForm(FlaskForm):
    username = StringField('اسم المستخدم', validators=[DataRequired(message='يرجى إدخال اسم المستخدم')])
    password = PasswordField('كلمة المرور', validators=[DataRequired(message='يرجى إدخال كلمة المرور')])
    remember = BooleanField('تذكرني')
    submit = SubmitField('تسجيل الدخول')

class EntryForm(FlaskForm):
    seller = SelectField('البائع', coerce=int, validators=[DataRequired()])
    potato_type = SelectField('نوع البطاطس', coerce=int, validators=[DataRequired()])
    weight = FloatField('الوزن (كجم)', validators=[DataRequired()])
    sacks_count = IntegerField('عدد الشكاير', validators=[DataRequired()])
    truck_number = StringField('رقم السيارة', validators=[Optional()])
    chamber_number = IntegerField('رقم العنبر', validators=[DataRequired()])
    date = DateField('التاريخ', validators=[DataRequired()])
    notes = TextAreaField('ملاحظات', validators=[Optional()])
    submit = SubmitField('حفظ')

class ExitForm(FlaskForm):
    buyer = SelectField('المشتري', coerce=int, validators=[DataRequired()])
    seller = SelectField('البائع', coerce=int, validators=[DataRequired()])
    potato_type = SelectField('نوع البطاطس', coerce=int, validators=[DataRequired()])
    weight = FloatField('الوزن (كجم)', validators=[DataRequired()])
    price_per_unit = FloatField('السعر للكيلو', validators=[DataRequired()])
    sacks_count = IntegerField('عدد الشكاير', validators=[DataRequired()])
    chamber_number = IntegerField('رقم العنبر', validators=[DataRequired()])
    date = DateField('التاريخ', validators=[DataRequired()])
    notes = TextAreaField('ملاحظات', validators=[Optional()])
    submit = SubmitField('حفظ')

class SellerForm(FlaskForm):
    name = StringField('اسم البائع', validators=[DataRequired(), Length(min=2, max=100)])
    phone = StringField('رقم الهاتف', validators=[Optional(), Length(max=20)])
    submit = SubmitField('حفظ')

class BuyerForm(FlaskForm):
    name = StringField('اسم المشتري', validators=[DataRequired(), Length(min=2, max=100)])
    phone = StringField('رقم الهاتف', validators=[Optional(), Length(max=20)])
    submit = SubmitField('حفظ')

class PotatoTypeForm(FlaskForm):
    name = StringField('نوع البطاطس', validators=[DataRequired(), Length(min=2, max=100)])
    submit = SubmitField('حفظ')

class ReportFilterForm(FlaskForm):
    seller = SelectField('البائع', coerce=int, validators=[Optional()])
    buyer = SelectField('المشتري', coerce=int, validators=[Optional()])
    potato_type = SelectField('نوع البطاطس', coerce=int, validators=[Optional()])
    chamber_number = IntegerField('رقم العنبر', validators=[Optional()])
    start_date = DateField('من تاريخ', validators=[Optional()])
    end_date = DateField('إلى تاريخ', validators=[Optional()])
    submit = SubmitField('تصفية')

class UserForm(FlaskForm):
    full_name = StringField('الاسم الكامل', validators=[
        DataRequired(message='يرجى إدخال الاسم الكامل'),
        Length(min=3, max=100, message='يجب أن يكون الاسم بين 3 و 100 حرف')
    ])
    username = StringField('اسم المستخدم', validators=[
        DataRequired(message='يرجى إدخال اسم المستخدم'),
        Length(min=3, max=80, message='يجب أن يكون اسم المستخدم بين 3 و 80 حرف')
    ])
    password = PasswordField('كلمة المرور', validators=[
        DataRequired(message='يرجى إدخال كلمة المرور'),
        Length(min=6, message='يجب أن تكون كلمة المرور 6 أحرف على الأقل')
    ])
    confirm_password = PasswordField('تأكيد كلمة المرور', validators=[
        DataRequired(message='يرجى تأكيد كلمة المرور'),
        EqualTo('password', message='كلمات المرور غير متطابقة')
    ])
    role = SelectField('الصلاحية', choices=[
        ('viewer', 'مستخدم عادي'),
        ('admin', 'مدير النظام')
    ], validators=[DataRequired(message='يرجى اختيار الصلاحية')])
    submit = SubmitField('حفظ')

    def validate_username(self, field):
        user = User.query.filter_by(username=field.data).first()
        if user:
            raise ValidationError('اسم المستخدم مستخدم بالفعل')

class EditUserForm(FlaskForm):
    full_name = StringField('الاسم الكامل', validators=[
        DataRequired(message='يرجى إدخال الاسم الكامل'),
        Length(min=3, max=100, message='يجب أن يكون الاسم بين 3 و 100 حرف')
    ])
    role = SelectField('الصلاحية', choices=[
        ('viewer', 'مستخدم عادي'),
        ('admin', 'مدير النظام')
    ], validators=[DataRequired(message='يرجى اختيار الصلاحية')])
    password = PasswordField('كلمة المرور الجديدة')
    confirm_password = PasswordField('تأكيد كلمة المرور الجديدة', validators=[
        EqualTo('password', message='كلمات المرور غير متطابقة')
    ])
    submit = SubmitField('تحديث') 