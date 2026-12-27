from django.contrib import admin
from django.urls import path
from django.contrib.auth import views as auth_views
from plans import views
from plans.auth_forms import TripLoginForm

urlpatterns = [
    path('people/post/<int:post_id>/react/', views.react, name='react'),
    path('admin/', admin.site.urls),

    path('', views.home, name='home'),
    path('service-worker.js', views.service_worker, name='service_worker'),
    path('install/', views.install_guide, name='install_guide'),

    path('signup/', views.signup, name='signup'),

    path('login/', auth_views.LoginView.as_view(
        template_name='login.html',
        authentication_form=TripLoginForm,
        redirect_authenticated_user=True,
        next_page='home'
    ), name='login'),

    path('logout/', auth_views.LogoutView.as_view(
        next_page='home'
    ), name='logout'),

    path('save/<int:place_id>/',
         views.toggle_save, name='toggle_save'),

    path('wishlist/', views.wishlist, name='wishlist'),
    
    path('share-story/<int:place_id>/',
         views.share_story, name='share_story'),

    path('stories/<int:place_id>/',
         views.place_stories, name='place_stories'),    
    path('stories/<int:story_id>/delete/', views.delete_story, name='delete_story'),

    path('photo/<int:photo_id>/',
         views.view_photo, name='view_photo'),
    path('people/', views.social_home, name='social_home'),
    path('people/reels/', views.social_reels, name='social_reels'),
    path('profile/', views.social_profile, name='social_profile'),
    path('profile/<str:username>/', views.social_profile, name='social_profile_user'),
    path('profile/avatar/<int:user_id>/', views.social_avatar, name='social_avatar'),
    path('follow/<str:username>/', views.follow_toggle, name='follow_toggle'),
    path('follow/accept/<int:edge_id>/', views.follow_accept, name='follow_accept'),
    path('close-friend/<int:user_id>/', views.close_friend_toggle, name='close_friend_toggle'),
    path('people/post/<int:post_id>/delete/', views.social_delete_post, name='social_delete_post'),
    path('people/post/<int:post_id>/comment/', views.social_comment, name='social_comment'),
    path('moment/new/', views.social_moment_create, name='social_moment_create'),
    path('social-media/<str:kind>/<int:media_id>/', views.social_media, name='social_media'),
    path('account/delete/', views.account_delete_page, name='account_delete_page'),
    path('account/delete/confirm/', views.account_delete, name='account_delete'),

    path('demo/', views.demo_social, name='demo_social'),
    path('my-experiences/', views.my_stories_manage, name='my_stories_manage'),
    path('my-history/clear/', views.clear_my_history, name='clear_my_history'),
    path('people/refresh/', views.social_refresh, name='social_refresh'),
]