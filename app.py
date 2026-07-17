import os
import uuid
from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
import boto3
from botocore.exceptions import ClientError
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "dev-secret-change-me")

DB_USER = os.getenv("DB_USER")
DB_PASS = os.getenv("DB_PASS")
DB_HOST = os.getenv("DB_HOST")
DB_NAME = os.getenv("DB_NAME", "ecommerce")

app.config["SQLALCHEMY_DATABASE_URI"] = (
    f"mysql+pymysql://{DB_USER}:{DB_PASS}@{DB_HOST}:3306/{DB_NAME}"
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

AWS_REGION = os.getenv("AWS_REGION", "ap-south-1")
S3_BUCKET = os.getenv("S3_BUCKET")
s3 = boto3.client("s3", region_name=AWS_REGION)


class Product(db.Model):
    __tablename__ = "products"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    description = db.Column(db.String(500))
    price = db.Column(db.Float, nullable=False)
    stock = db.Column(db.Integer, default=0)
    image_key = db.Column(db.String(255))  # S3 object key

    def image_url(self):
        if not self.image_key:
            return None
        return f"https://{S3_BUCKET}.s3.{AWS_REGION}.amazonaws.com/{self.image_key}"


class Order(db.Model):
    __tablename__ = "orders"
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"))
    quantity = db.Column(db.Integer, default=1)
    customer_name = db.Column(db.String(120))
    customer_email = db.Column(db.String(120))
    total_price = db.Column(db.Float)


@app.route("/")
def index():
    products = Product.query.all()
    return render_template("index.html", products=products)


@app.route("/product/<int:product_id>")
def product_detail(product_id):
    product = Product.query.get_or_404(product_id)
    return render_template("product.html", product=product)


@app.route("/order/<int:product_id>", methods=["POST"])
def place_order(product_id):
    product = Product.query.get_or_404(product_id)
    qty = int(request.form.get("quantity", 1))

    if qty < 1 or qty > product.stock:
        flash("Invalid quantity or insufficient stock.")
        return redirect(url_for("product_detail", product_id=product_id))

    order = Order(
        product_id=product.id,
        quantity=qty,
        customer_name=request.form.get("name"),
        customer_email=request.form.get("email"),
        total_price=product.price * qty,
    )
    product.stock -= qty
    db.session.add(order)
    db.session.commit()
    flash(f"Order placed! Total: Rs.{order.total_price:.2f}")
    return redirect(url_for("index"))


@app.route("/admin/add-product", methods=["GET", "POST"])
def add_product():
    if request.method == "POST":
        name = request.form.get("name")
        description = request.form.get("description")
        price = float(request.form.get("price"))
        stock = int(request.form.get("stock", 0))

        image_key = None
        file = request.files.get("image")
        if file and file.filename:
            ext = file.filename.rsplit(".", 1)[-1]
            image_key = f"products/{uuid.uuid4().hex}.{ext}"
            try:
                s3.upload_fileobj(
                    file, S3_BUCKET, image_key,
                    ExtraArgs={"ContentType": file.content_type}
                )
            except ClientError as e:
                flash(f"Image upload failed: {e}")
                image_key = None

        product = Product(
            name=name, description=description,
            price=price, stock=stock, image_key=image_key
        )
        db.session.add(product)
        db.session.commit()
        flash("Product added successfully.")
        return redirect(url_for("index"))

    return render_template("add_product.html")


@app.route("/health")
def health():
    """Used by the ALB target group health check."""
    try:
        db.session.execute(db.text("SELECT 1"))
        return {"status": "ok"}, 200
    except Exception as e:
        return {"status": "error", "detail": str(e)}, 500


@app.cli.command("init-db")
def init_db():
    """Run with: flask init-db"""
    db.create_all()
    print("Tables created.")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
